"""Create an isolated MLflow model runtime for container validation."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

import mlflow
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from sentimentops.api.model_service import artifact_path_from_uri
from sentimentops.registry.mlflow_registry import log_registered_model, promote_approved


def directory_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    for item in sorted(path.rglob("*")):
        if item.is_file():
            digest.update(item.relative_to(path).as_posix().encode("utf-8"))
            digest.update(item.read_bytes())
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20261128)
    parser.add_argument("--code-commit", default=os.getenv("GIT_COMMIT", "unknown"))
    parser.add_argument("--release", default=os.getenv("MODEL_RELEASE", "local"))
    args = parser.parse_args()
    runtime = args.output_dir.resolve()
    runtime.mkdir(parents=True, exist_ok=True)
    texts = [
        "great excellent service",
        "wonderful helpful staff",
        "great helpful flight",
        "bad terrible delay",
        "awful disappointing support",
        "bad delay support",
    ]
    labels = ["positive", "positive", "positive", "negative", "negative", "negative"]
    model = Pipeline(
        [("tfidf", TfidfVectorizer()), ("classifier", LogisticRegression(max_iter=1000, random_state=args.seed))]
    )
    model.fit(texts, labels)
    db_path = runtime / "mlflow.db"
    result = log_registered_model(
        db_path=db_path,
        artifact_root=runtime / "artifacts",
        experiment_name="container-validation",
        model_name="synthetic-container-model",
        model=model,
        sample_input=texts[:2],
        metrics={"f1_macro": 1.0},
        params={"dataset_sha256": "synthetic-container-fixture", "seed": str(args.seed)},
        tags={
            "phase": "5b",
            "model_status": "synthetic",
            "source_commit": args.code_commit,
            "release": args.release,
        },
    )
    promote_approved(
        db_path=db_path,
        model_name=result["registered_model"],
        version=result["version"],
        acceptance_passed=True,
    )
    loaded = mlflow.pyfunc.load_model(result["model_uri"])
    artifact_path = artifact_path_from_uri(loaded.metadata.artifact_path)
    manifest = {
        "artifact_id": f"{result['registered_model']}:{result['version']}:{result['run_id']}",
        "model_name": result["registered_model"],
        "model_version": result["version"],
        "run_id": result["run_id"],
        "alias": "approved",
        "artifact_sha256": directory_sha256(artifact_path),
        "artifact_path_relative": artifact_path.relative_to(runtime).as_posix(),
        "dataset": "synthetic fixture; no real text data",
        "seed": args.seed,
        "source_commit": args.code_commit,
        "release": args.release,
        "dependencies_sha256": hashlib.sha256(Path("requirements.lock").read_bytes()).hexdigest(),
    }
    (runtime / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
