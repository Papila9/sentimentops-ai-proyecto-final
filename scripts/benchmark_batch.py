"""Compare individual and vectorized batch inference with synthetic texts."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from fastapi.testclient import TestClient
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from sentimentops.api.app import create_app
from sentimentops.api.model_service import ModelService, ModelSettings
from sentimentops.registry.mlflow_registry import log_registered_model, promote_approved


def synthetic_texts(count: int, seed: int) -> list[str]:
    rng = random.Random(seed)
    fragments = ("great helpful service", "bad delayed flight", "neutral status update", "excellent support")
    return [f"{fragments[index % len(fragments)]} sample-{rng.randrange(1_000_000)}" for index in range(count)]


@contextmanager
def load_service() -> Iterator[tuple[ModelService, str]]:
    academic = ModelService()
    academic.load()
    if academic.ready:
        yield academic, "academic-approved-v2"
        return
    with tempfile.TemporaryDirectory(prefix="sentimentops-benchmark-") as directory:
        root = Path(directory)
        texts = ["great helpful service", "excellent support", "bad delayed flight", "awful delay"]
        labels = ["positive", "positive", "negative", "negative"]
        model = Pipeline([("tfidf", TfidfVectorizer()), ("classifier", LogisticRegression(max_iter=1_000))])
        model.fit(texts, labels)
        result = log_registered_model(
            db_path=root / "mlflow.db",
            artifact_root=root / "artifacts",
            experiment_name="phase7-benchmark",
            model_name="phase7-synthetic-model",
            model=model,
            sample_input=texts[:2],
            metrics={"f1_macro": 1.0},
            params={"seed": 42},
            tags={"phase": "7", "synthetic": "true"},
        )
        promote_approved(db_path=root / "mlflow.db", model_name="phase7-synthetic-model", version=result["version"], acceptance_passed=True)
        service = ModelService(
            ModelSettings(
                tracking_uri=f"sqlite:///{(root / 'mlflow.db').as_posix()}",
                model_name="phase7-synthetic-model",
                model_version=result["version"],
                expected_run_id=result["run_id"],
            )
        )
        service.load()
        yield service, "synthetic-fallback"


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round((len(ordered) - 1) * fraction))]


def measure(client: TestClient, texts: list[str], mode: str, batch_size: int, warmup: int) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    for text in texts[:warmup]:
        endpoint = "/predict" if mode == "individual" else "/predict/batch"
        payload = {"text": text} if mode == "individual" else {"texts": [text] * batch_size}
        client.post(endpoint, json=payload)
    latencies: list[float] = []
    outputs: list[dict[str, Any]] = []
    statuses: list[int] = []
    started_total = time.perf_counter()
    chunks = [texts[index : index + batch_size] for index in range(0, len(texts), batch_size)]
    for chunk in chunks:
        started = time.perf_counter()
        if mode == "individual":
            response = client.post("/predict", json={"text": chunk[0]})
        else:
            response = client.post("/predict/batch", json={"texts": chunk})
        latencies.append((time.perf_counter() - started) * 1_000)
        statuses.append(response.status_code)
        if response.status_code == 200:
            body = response.json()
            outputs.extend([body] if mode == "individual" else body["predictions"])
    total_seconds = time.perf_counter() - started_total
    successes = sum(status < 400 for status in statuses)
    record = {
        "mode": mode,
        "batch_size": batch_size,
        "texts": len(texts),
        "requests": len(chunks),
        "total_seconds": total_seconds,
        "requests_per_second": len(chunks) / total_seconds,
        "texts_per_second": len(texts) / total_seconds,
        "mean_ms_per_text": total_seconds * 1_000 / len(texts),
        "latency_p50_ms": percentile(latencies, 0.50),
        "latency_p95_ms": percentile(latencies, 0.95),
        "latency_p99_ms": percentile(latencies, 0.99),
        "errors": sum(status >= 400 for status in statuses),
        "availability_observed": successes / len(statuses),
        "cpu_percent": None,
        "rss_mb": None,
        "max_rss_mb": None,
        "resource_metrics_available": False,
        "resource_metrics_reason": "psutil is not installed in the project environment",
    }
    return record, outputs


def summary(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    for key in sorted({(record["mode"], record["batch_size"]) for record in records}):
        subset = [record for record in records if (record["mode"], record["batch_size"]) == key]
        result.append({
            "mode": key[0],
            "batch_size": key[1],
            "repetitions": len(subset),
            "median_texts_per_second": statistics.median(item["texts_per_second"] for item in subset),
            "stdev_texts_per_second": statistics.stdev(item["texts_per_second"] for item in subset),
            "median_total_seconds": statistics.median(item["total_seconds"] for item in subset),
            "median_latency_p95_ms": statistics.median(item["latency_p95_ms"] for item in subset),
            "median_mean_ms_per_text": statistics.median(item["mean_ms_per_text"] for item in subset),
            "all_equivalent": all(item["equivalent_to_individual"] for item in subset),
        })
    return result


def chart(summary_rows: list[dict[str, Any]], output_dir: Path) -> None:
    labels = [f"{row['mode']}:{row['batch_size']}" for row in summary_rows]
    for field, title, filename in (
        ("median_texts_per_second", "Median texts per second", "texts_per_second.png"),
        ("median_total_seconds", "Median total seconds", "total_seconds.png"),
        ("median_latency_p95_ms", "Median p95 request latency (ms)", "latency_p95.png"),
    ):
        plt.figure(figsize=(9, 4))
        plt.bar(labels, [row[field] for row in summary_rows])
        plt.ylabel(field)
        plt.title(title)
        plt.xticks(rotation=30, ha="right")
        plt.tight_layout()
        plt.savefig(output_dir / filename, dpi=140)
        plt.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--texts", type=int, default=300)
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--warmup", type=int, default=10)
    parser.add_argument("--output-dir", type=Path, default=Path("evidence/phase7"))
    args = parser.parse_args()
    if args.texts < 300 or args.repetitions < 5:
        raise ValueError("the approved design requires at least 300 texts and 5 repetitions")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    texts = synthetic_texts(args.texts, args.seed)
    configurations = [("individual", 1), ("batch", 1), ("batch", 5), ("batch", 10), ("batch", 20)]
    excluded = {"batch_size": 50, "reason": "API contract max_batch_size is 32"}
    records: list[dict[str, Any]] = []
    with load_service() as (service, model_source):
        with TestClient(create_app(service)) as client:
            baseline: list[dict[str, Any]] | None = None
            for repetition in range(args.repetitions):
                order = configurations if repetition % 2 == 0 else list(reversed(configurations))
                for mode, batch_size in order:
                    record, outputs = measure(client, texts, mode, batch_size, args.warmup)
                    if mode == "individual":
                        baseline = outputs
                    equivalent = baseline is not None and len(outputs) == len(baseline) and all(
                        left["predicted_label"] == right["predicted_label"]
                        and abs(left["predicted_probability"] - right["predicted_probability"]) <= 1e-12
                        for left, right in zip(outputs, baseline or [], strict=True)
                    )
                    record["repetition"] = repetition + 1
                    record["equivalent_to_individual"] = equivalent
                    records.append(record)
        model_info = service.model_info
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    working_tree_status = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, check=True).stdout
    working_tree_diff = subprocess.run(["git", "diff", "--binary"], capture_output=True, check=True).stdout
    metadata = {
        "observed_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "python": sys.version,
        "platform": platform.platform(),
        "processor": platform.processor(),
        "cpu_count": os.cpu_count(),
        "commit": commit,
        "working_tree_dirty": bool(working_tree_status.strip()),
        "working_tree_diff_sha256": hashlib.sha256(working_tree_diff).hexdigest(),
        "model_source": model_source,
        "model_info": model_info,
        "texts": args.texts,
        "seed": args.seed,
        "repetitions": args.repetitions,
        "warmup": args.warmup,
        "concurrency": 1,
        "excluded_configurations": [excluded],
        "slo_individual_p95_ms": 200,
        "slo_availability": 0.99,
        "slo_max_5xx_rate": 0.01,
    }
    rows = summary(records)
    (args.output_dir / "benchmark.json").write_text(json.dumps({"metadata": metadata, "records": records, "summary": rows}, indent=2) + "\n", encoding="utf-8")
    with (args.output_dir / "benchmark_repetitions.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)
    (args.output_dir / "benchmark_summary.csv").write_text("mode,batch_size,repetitions,median_texts_per_second,stdev_texts_per_second,median_total_seconds,median_latency_p95_ms,median_mean_ms_per_text,all_equivalent\n" + "\n".join(
        ",".join(str(row[field]) for field in ("mode", "batch_size", "repetitions", "median_texts_per_second", "stdev_texts_per_second", "median_total_seconds", "median_latency_p95_ms", "median_mean_ms_per_text", "all_equivalent")) for row in rows
    ) + "\n", encoding="utf-8")
    chart(rows, args.output_dir)
    print(json.dumps({"metadata": metadata, "summary": rows}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
