"""Load and serve an immutable MLflow model version."""

from __future__ import annotations

import hashlib
import logging
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse
from uuid import uuid4

import mlflow
import pandas as pd
from mlflow.tracking import MlflowClient

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class ModelSettings:
    tracking_uri: str = "sqlite:///mlflow.db"
    model_name: str = "sentimentops-logistic-regression"
    model_version: str = "2"
    expected_run_id: str = "0dd4f73e72af417f8ad6f853ede58265"
    max_text_length: int = 5_000
    max_batch_size: int = 32
    artifact_sha256: str | None = None
    experimental_failures_enabled: bool = False
    experimental_latency_ms: int = 0
    experimental_error_mode: str = ""
    drift_monitor_enabled: bool = False

    @classmethod
    def from_environment(cls) -> ModelSettings:
        experimental_enabled = os.getenv("OBSERVABILITY_EXPERIMENTAL_ENABLED", "false").lower() == "true"
        return cls(
            tracking_uri=os.getenv("MLFLOW_TRACKING_URI", cls.tracking_uri),
            model_name=os.getenv("MODEL_NAME", cls.model_name),
            model_version=os.getenv("MODEL_VERSION", cls.model_version),
            expected_run_id=os.getenv("MODEL_RUN_ID", cls.expected_run_id),
            max_text_length=int(os.getenv("MAX_TEXT_LENGTH", str(cls.max_text_length))),
            max_batch_size=int(os.getenv("MAX_BATCH_SIZE", str(cls.max_batch_size))),
            artifact_sha256=os.getenv("MODEL_ARTIFACT_SHA256"),
            experimental_failures_enabled=experimental_enabled,
            experimental_latency_ms=min(int(os.getenv("OBSERVABILITY_LATENCY_MS", "0")), 2_000),
            experimental_error_mode=os.getenv("OBSERVABILITY_ERROR_MODE", ""),
            drift_monitor_enabled=os.getenv("DRIFT_MONITOR_ENABLED", "false").lower() == "true",
        )


def _directory_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    for item in sorted(path.rglob("*")):
        if item.is_file():
            digest.update(item.relative_to(path).as_posix().encode("utf-8"))
            digest.update(item.read_bytes())
    return digest.hexdigest()


def artifact_path_from_uri(uri: str) -> Path:
    """Convert a local MLflow file URI correctly on Windows and Linux."""
    parsed = urlparse(uri)
    if parsed.scheme != "file":
        return Path(uri)
    path = unquote(parsed.path)
    if parsed.netloc:
        path = f"//{parsed.netloc}{path}"
    if os.name == "nt" and path.startswith("/") and len(path) > 2 and path[2] == ":":
        path = path[1:]
    return Path(path)


class ModelService:
    """Own the loaded model and expose prediction operations without logging text."""

    def __init__(self, settings: ModelSettings | None = None) -> None:
        self.settings = settings or ModelSettings.from_environment()
        self.model: Any | None = None
        self._probability_model: Any | None = None
        self.model_info: dict[str, Any] = {}
        self.load_error: str | None = None
        self._artifact_tempdir: tempfile.TemporaryDirectory[str] | None = None

    @property
    def ready(self) -> bool:
        return self.model is not None and self.load_error is None

    def load(self) -> None:
        try:
            mlflow.set_tracking_uri(self.settings.tracking_uri)
            client = MlflowClient()
            version = client.get_model_version(self.settings.model_name, self.settings.model_version)
            approved = client.get_model_version_by_alias(self.settings.model_name, "approved")
            if str(approved.version) != self.settings.model_version:
                raise RuntimeError("configured model version is not the approved alias version")
            if self.settings.expected_run_id and version.run_id != self.settings.expected_run_id:
                raise RuntimeError("configured model version has an unexpected MLflow run ID")
            # Resolve the registered model to a writable local cache first. MLflow
            # may create ``registered_model_meta`` while loading a model; the
            # source artifact mount must remain read-only and must be verified
            # before deserialization.
            download_uri = client.get_model_version_download_uri(
                self.settings.model_name, self.settings.model_version
            )
            artifact_path = artifact_path_from_uri(download_uri)
            artifact_hash = _directory_sha256(artifact_path)
            if self.settings.artifact_sha256 and artifact_hash != self.settings.artifact_sha256:
                raise RuntimeError("model artifact integrity check failed")
            self._artifact_tempdir = tempfile.TemporaryDirectory(prefix="sentimentops-model-")
            writable_artifact_path = Path(self._artifact_tempdir.name) / "model"
            shutil.copytree(artifact_path, writable_artifact_path)
            loaded = mlflow.pyfunc.load_model(str(writable_artifact_path))
            inner = loaded.unwrap_python_model().model
            if not hasattr(inner, "predict_proba") or not hasattr(inner, "classes_"):
                raise RuntimeError("loaded model does not expose class probabilities")
            self.model = loaded
            self._probability_model = inner
            self.model_info = {
                "name": self.settings.model_name,
                "version": self.settings.model_version,
                "run_id": version.run_id,
                "alias": "approved",
                "artifact_sha256": artifact_hash,
                "signature": str(loaded.metadata.signature) if loaded.metadata.signature else None,
            }
            LOGGER.info("model_loaded version=%s run_id=%s", version.version, version.run_id)
        except Exception as error:  # readiness must remain false for every load failure
            if self._artifact_tempdir is not None:
                self._artifact_tempdir.cleanup()
                self._artifact_tempdir = None
            self.model = None
            self._probability_model = None
            self.model_info = {}
            self.load_error = str(error)
            LOGGER.error("model_load_failed error_type=%s error=%s", type(error).__name__, str(error))

    def predict_one(self, text: str) -> dict[str, Any]:
        return self.predict_many([text])[0]

    def predict_many(self, texts: list[str]) -> list[dict[str, Any]]:
        if not self.ready:
            raise RuntimeError("model is not ready")
        if not texts:
            return []
        frame = pd.DataFrame({"text": texts})
        labels = self.model.predict(frame)
        inner = self._probability_model
        if inner is None:
            raise RuntimeError("probability model is not ready")
        probabilities = inner.predict_proba(texts)
        classes = list(inner.classes_)
        return [
            {
                "predicted_label": str(label),
                "predicted_probability": float(probability[classes.index(str(label))]),
            }
            for label, probability in zip(labels, probabilities, strict=True)
        ]

    def request_id(self) -> str:
        return str(uuid4())
