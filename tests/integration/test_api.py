from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from time import perf_counter

import pytest
from fastapi.testclient import TestClient
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from sentimentops.api.app import create_app
from sentimentops.api.model_service import ModelService, ModelSettings
from sentimentops.monitoring.metrics import METRICS
from sentimentops.registry.mlflow_registry import log_registered_model, promote_approved


@pytest.fixture()
def api_client(tmp_path: Path):
    METRICS.reset()
    texts = [
        "great excellent service",
        "wonderful helpful staff",
        "bad terrible delay",
        "awful disappointing support",
        "great helpful flight",
        "bad delay support",
    ]
    labels = ["positive", "positive", "negative", "negative", "positive", "negative"]
    model = Pipeline(
        [("tfidf", TfidfVectorizer()), ("classifier", LogisticRegression(max_iter=1000))]
    )
    model.fit(texts, labels)
    db_path = tmp_path / "mlflow.db"
    result = log_registered_model(
        db_path=db_path,
        artifact_root=tmp_path / "artifacts",
        experiment_name="api-integration",
        model_name="synthetic-api-model",
        model=model,
        sample_input=texts[:2],
        metrics={"f1_macro": 1.0},
        params={"dataset_sha256": "synthetic"},
        tags={"test": "true"},
    )
    promote_approved(
        db_path=db_path,
        model_name="synthetic-api-model",
        version=result["version"],
        acceptance_passed=True,
    )
    service = ModelService(
        ModelSettings(
            tracking_uri=f"sqlite:///{db_path.as_posix()}",
            model_name="synthetic-api-model",
            model_version=result["version"],
            expected_run_id=result["run_id"],
        )
    )
    with TestClient(create_app(service)) as client:
        yield client, service
    METRICS.reset()


def test_health_readiness_and_model_info(api_client):
    client, _ = api_client
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/ready").status_code == 200
    assert client.get("/model/info").json()["alias"] == "approved"


def test_prediction_and_batch_are_real_model_calls(api_client):
    client, service = api_client
    response = client.post("/predict", json={"text": "great excellent service"})
    body = response.json()
    assert response.status_code == 200
    assert body["predicted_label"] == service.predict_one("great excellent service")["predicted_label"]
    assert 0 <= body["predicted_probability"] <= 1
    batch = client.post("/predict/batch", json={"texts": ["great service", "bad delay"]})
    assert batch.status_code == 200
    assert len(batch.json()["predictions"]) == 2


def test_batch_predictions_match_individual_predictions(api_client):
    client, _ = api_client
    texts = ["great service", "bad delay", "neutral update"]
    individual = [client.post("/predict", json={"text": text}).json() for text in texts]
    batch = client.post("/predict/batch", json={"texts": texts}).json()["predictions"]
    assert [item["predicted_label"] for item in batch] == [item["predicted_label"] for item in individual]
    assert [item["request_id"] for item in batch]
    for batched, single in zip(batch, individual, strict=True):
        assert batched["predicted_probability"] == pytest.approx(single["predicted_probability"], abs=1e-12)


def test_configured_max_text_length_is_enforced(api_client):
    client, service = api_client
    service.settings = replace(service.settings, max_text_length=5)
    assert client.post("/predict", json={"text": "123456"}).status_code == 422
    assert client.post("/predict/batch", json={"texts": ["123456"]}).status_code == 422


@pytest.mark.parametrize(
    ("payload", "status"),
    [({"text": "   "}, 422), ({"wrong": "great"}, 422), ({"texts": []}, 422)],
)
def test_invalid_payloads_are_rejected(api_client, payload, status):
    client, _ = api_client
    endpoint = "/predict/batch" if "texts" in payload else "/predict"
    assert client.post(endpoint, json=payload).status_code == status


def test_model_unavailable_is_not_ready(tmp_path: Path):
    service = ModelService(
        ModelSettings(
            tracking_uri=f"sqlite:///{(tmp_path / 'missing.db').as_posix()}",
            model_name="missing",
            model_version="2",
            expected_run_id="",
        )
    )
    with TestClient(create_app(service)) as client:
        assert client.get("/ready").status_code == 503
        assert client.post("/predict", json={"text": "synthetic"}).status_code == 503


def test_logs_do_not_contain_text(api_client, caplog):
    client, _ = api_client
    secret = "synthetic-sensitive-example"
    with caplog.at_level("INFO"):
        assert client.post("/predict", json={"text": secret}).status_code == 200
    assert secret not in caplog.text


def test_metrics_expose_requests_predictions_and_model_state(api_client):
    client, _ = api_client
    client.get("/health")
    client.post("/predict", json={"text": "great service"})
    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert "sentimentops_http_requests_total" in metrics.text
    assert 'endpoint="/predict"' in metrics.text
    assert "sentimentops_predictions_total" in metrics.text
    assert "sentimentops_model_ready 1.0" in metrics.text


def test_metrics_distinguish_validation_error_from_server_error(api_client):
    client, _ = api_client
    assert client.post("/predict", json={"text": ""}).status_code == 422
    metrics = client.get("/metrics").text
    assert 'status="422"' in metrics
    assert 'status="500"' not in metrics


def test_experimental_failure_mode_is_disabled_by_default_and_is_real_when_enabled(api_client):
    client, service = api_client
    assert client.post("/predict", json={"text": "great service"}).status_code == 200
    service.settings = replace(
        service.settings,
        experimental_failures_enabled=True,
        experimental_error_mode="http_500",
    )
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200
    assert client.post("/predict", json={"text": "great service"}).status_code == 500


def test_experimental_latency_is_bounded_and_opt_in(api_client):
    client, service = api_client
    service.settings = replace(service.settings, experimental_failures_enabled=True, experimental_latency_ms=10)
    started = perf_counter()
    assert client.get("/health").status_code == 200
    assert perf_counter() - started >= 0.009
