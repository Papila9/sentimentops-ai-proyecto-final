"""Persistent local MLflow tracking and Model Registry operations."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import mlflow
from mlflow.models import infer_signature
from mlflow.tracking import MlflowClient


class SentimentPyFunc(mlflow.pyfunc.PythonModel):
    """Normalize serving inputs before delegating to the sklearn pipeline."""

    def __init__(self, model: Any) -> None:
        self.model = model

    def predict(self, context, model_input, params=None):
        if hasattr(model_input, "columns") and "text" in model_input.columns:
            values = model_input["text"].astype(str).tolist()
        elif hasattr(model_input, "tolist"):
            values = model_input.tolist()
        else:
            values = list(model_input)
        return self.model.predict([str(value) for value in values])


def tracking_uri(db_path: Path) -> str:
    return f"sqlite:///{db_path.resolve().as_posix()}"


def log_registered_model(
    *,
    db_path: Path,
    artifact_root: Path,
    experiment_name: str,
    model_name: str,
    model: Any,
    sample_input: list[str],
    metrics: dict[str, float],
    params: dict[str, Any],
    tags: dict[str, str],
) -> dict[str, str]:
    artifact_root.mkdir(parents=True, exist_ok=True)
    mlflow.set_tracking_uri(tracking_uri(db_path))
    client = MlflowClient()
    experiment = client.get_experiment_by_name(experiment_name)
    if experiment is None:
        client.create_experiment(experiment_name, artifact_location=artifact_root.resolve().as_uri())
    mlflow.set_experiment(experiment_name)
    # A one-column DataFrame produces a serving example with a stable named input.
    import pandas as pd

    sample_frame = pd.DataFrame({"text": sample_input})
    wrapped = SentimentPyFunc(model)
    signature = infer_signature(sample_frame, wrapped.predict(None, sample_frame))
    with mlflow.start_run() as run:
        mlflow.log_params({key: str(value) for key, value in params.items()})
        mlflow.log_metrics({key: float(value) for key, value in metrics.items()})
        mlflow.set_tags(tags)
        info = mlflow.pyfunc.log_model(
            name="model",
            python_model=wrapped,
            signature=signature,
            input_example=sample_frame,
            registered_model_name=model_name,
        )
        versions = list(MlflowClient().search_model_versions(f"name='{model_name}'"))
        version = max(versions, key=lambda item: int(item.version)).version
        MlflowClient().set_registered_model_alias(model_name, "candidate", version)
        return {
            "run_id": run.info.run_id,
            "model_uri": info.model_uri,
            "registered_model": model_name,
            "version": str(version),
        }


def load_alias(*, db_path: Path, model_name: str, alias: str = "candidate") -> Any:
    mlflow.set_tracking_uri(tracking_uri(db_path))
    return mlflow.pyfunc.load_model(f"models:/{model_name}@{alias}")


def promote_approved(*, db_path: Path, model_name: str, version: str, acceptance_passed: bool) -> bool:
    """Promote only accepted candidates; rejected candidates cannot move approved."""
    if not acceptance_passed:
        return False
    mlflow.set_tracking_uri(tracking_uri(db_path))
    MlflowClient().set_registered_model_alias(model_name, "approved", version)
    return True
