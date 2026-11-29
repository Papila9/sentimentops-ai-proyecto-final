from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from sentimentops.registry.mlflow_registry import load_alias, log_registered_model, promote_approved


def test_real_mlflow_registry_round_trip(tmp_path: Path):
    model = Pipeline(
        [
            ("tfidf", TfidfVectorizer()),
            ("classifier", LogisticRegression(max_iter=1000)),
        ]
    )
    texts = ["great flight", "excellent service", "terrible delay", "bad support"]
    labels = ["positive", "positive", "negative", "negative"]
    model.fit(texts, labels)
    result = log_registered_model(
        db_path=tmp_path / "mlflow.db",
        artifact_root=tmp_path / "artifacts",
        experiment_name="integration",
        model_name="integration-model",
        model=model,
        sample_input=texts[:2],
        metrics={"f1_macro": 1.0},
        params={"dataset_sha256": "synthetic"},
        tags={"test": "true"},
    )
    assert result["version"] == "1"
    loaded = load_alias(db_path=tmp_path / "mlflow.db", model_name="integration-model")
    predictions = loaded.predict(pd.DataFrame({"text": ["great service"]}))
    assert len(predictions) == 1


def test_rejected_candidate_cannot_move_approved_alias(tmp_path: Path):
    model = Pipeline([
        ("tfidf", TfidfVectorizer()),
        ("classifier", LogisticRegression(max_iter=1000)),
    ])
    texts = ["great flight", "excellent service", "terrible delay", "bad support"]
    model.fit(texts, ["positive", "positive", "negative", "negative"])
    result = log_registered_model(
        db_path=tmp_path / "mlflow.db",
        artifact_root=tmp_path / "artifacts",
        experiment_name="promotion",
        model_name="promotion-model",
        model=model,
        sample_input=texts[:2],
        metrics={"f1_macro": 1.0},
        params={"dataset_sha256": "synthetic"},
        tags={"test": "true"},
    )
    assert promote_approved(
        db_path=tmp_path / "mlflow.db",
        model_name="promotion-model",
        version=result["version"],
        acceptance_passed=True,
    )
    assert not promote_approved(
        db_path=tmp_path / "mlflow.db",
        model_name="promotion-model",
        version=result["version"],
        acceptance_passed=False,
    )
