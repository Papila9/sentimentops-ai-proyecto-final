"""Run the complete Phase 2 pipeline from a source CSV."""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
from pathlib import Path

from sentimentops.data.prepare import normalize_text, prepare_dataset
from sentimentops.data.split import grouped_holdout
from sentimentops.registry.mlflow_registry import log_registered_model, promote_approved
from sentimentops.training.evaluate import train_models


def read_processed(path: Path) -> tuple[list[str], list[str]]:
    with path.open("r", encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    return [row["text"] for row in rows], [row["airline_sentiment"] for row in rows]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--acceptance-config", type=Path)
    parser.add_argument("--tracking-db", type=Path)
    parser.add_argument("--artifact-root", type=Path)
    parser.add_argument("--no-register", action="store_true")
    parser.add_argument("--no-promote", action="store_true")
    args = parser.parse_args()
    root = args.project_root.resolve()
    reports = (args.output_dir or root / "reports" / "phase3" / "academic-rerun").resolve()
    prepared = reports / "processed"
    acceptance_path = (args.acceptance_config or root / "configs" / "acceptance.json").resolve()
    acceptance_config = json.loads(acceptance_path.read_text(encoding="utf-8"))
    manifest = prepare_dataset(args.source.resolve(), prepared)
    manifest_path = reports / "dataset_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    texts, labels = read_processed(prepared / "Tweets_clean.csv")
    train_idx, test_idx, split = grouped_holdout(texts, labels)
    split["test_order_sha256"] = hashlib.sha256(",".join(str(index) for index in test_idx).encode("ascii")).hexdigest()
    x_train, y_train = [texts[i] for i in train_idx], [labels[i] for i in train_idx]
    x_test, y_test = [texts[i] for i in test_idx], [labels[i] for i in test_idx]
    groups = [normalize_text(texts[i]) for i in train_idx]
    results, fitted_models = train_models(x_train, y_train, groups, x_test, y_test, ["negative", "neutral", "positive"])
    report = {
        "dataset": manifest,
        "split": split,
        "models": results,
        "historical_baseline": {
            "grouped_logistic_f1_macro": 0.7437,
            "grouped_logistic_accuracy": 0.7927,
            "grouped_random_forest_f1_macro": 0.6787,
            "grouped_random_forest_accuracy": 0.7452,
        },
        "dependencies": {
            name: importlib.metadata.version(name) for name in ("mlflow", "numpy", "pandas", "scikit-learn")
        },
    }
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "pipeline_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    logistic = results["logistic_regression"]
    checks = {
        "f1_macro": logistic["f1_macro"] >= acceptance_config["minimum_f1_macro"],
        "accuracy": logistic["accuracy"] >= acceptance_config["minimum_accuracy"],
        "negative_recall": logistic["classification_report"]["negative"]["recall"]
        >= acceptance_config["minimum_negative_recall"],
        "group_overlap": (not acceptance_config["require_zero_group_overlap"]) or split["group_overlap"] == 0,
    }
    acceptance = all(checks.values())
    report["acceptance"] = {
        "config": acceptance_config,
        "checks": checks,
        "passed": acceptance,
        "promotion_blocked_if_false": True,
    }
    (reports / "pipeline_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    registry = None
    if not args.no_register:
        registry = log_registered_model(
            db_path=(args.tracking_db or root / "mlflow.db").resolve(),
            artifact_root=(args.artifact_root or root / "mlartifacts").resolve(),
            experiment_name="SentimentOps_AI_Phase3",
            model_name="sentimentops-logistic-regression",
            model=fitted_models["logistic_regression"],
            sample_input=x_train[:2],
            metrics={"accuracy": logistic["accuracy"], "f1_macro": logistic["f1_macro"]},
            params={
                "dataset_sha256": manifest["processed"]["sha256"],
                "group_overlap": split["group_overlap"],
                "random_state": 42,
            },
            tags={"phase": "3", "acceptance_passed": str(acceptance).lower(), "model_status": "candidate"},
        )
    report["mlflow"] = registry
    if acceptance and registry and not args.no_promote:
        db_path = (args.tracking_db or root / "mlflow.db").resolve()
        promote_approved(
            db_path=db_path,
            model_name=registry["registered_model"],
            version=registry["version"],
            acceptance_passed=acceptance,
        )
    print(
        json.dumps(
            {"report": str(reports / "pipeline_report.json"), "acceptance_passed": acceptance, "registry": registry},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if acceptance else 2


if __name__ == "__main__":
    raise SystemExit(main())
