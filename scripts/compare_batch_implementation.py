"""Brief model-layer comparison of the pre-vectorized and vectorized batch paths."""

from __future__ import annotations

import json
import random
import statistics
import subprocess
import time
from pathlib import Path

from sentimentops.api.model_service import ModelService


def synthetic_texts(count: int, seed: int) -> list[str]:
    rng = random.Random(seed)
    fragments = ("great helpful service", "bad delayed flight", "neutral status update", "excellent support")
    return [f"{fragments[index % len(fragments)]} sample-{rng.randrange(1_000_000)}" for index in range(count)]


def main() -> int:
    texts = synthetic_texts(300, 42)
    service = ModelService()
    service.load()
    if not service.ready:
        raise RuntimeError(f"academic model unavailable: {service.load_error}")
    records = []
    baseline_outputs = None
    for repetition in range(3):
        for implementation in ("pre-vectorized-loop", "vectorized-predict-many"):
            for _ in range(2):
                chunks = [texts[index : index + 20] for index in range(0, len(texts), 20)]
                started = time.perf_counter()
                outputs = []
                for chunk in chunks:
                    if implementation == "pre-vectorized-loop":
                        outputs.extend(service.predict_one(text) for text in chunk)
                    else:
                        outputs.extend(service.predict_many(chunk))
                elapsed = time.perf_counter() - started
            if baseline_outputs is None:
                baseline_outputs = outputs
            equivalent = all(
                left["predicted_label"] == right["predicted_label"]
                and abs(left["predicted_probability"] - right["predicted_probability"]) <= 1e-12
                for left, right in zip(outputs, baseline_outputs, strict=True)
            )
            records.append({
                "repetition": repetition + 1,
                "implementation": implementation,
                "batch_size": 20,
                "texts": len(texts),
                "elapsed_seconds": elapsed,
                "texts_per_second": len(texts) / elapsed,
                "equivalent_to_first_result": equivalent,
            })
    grouped = {}
    for implementation in ("pre-vectorized-loop", "vectorized-predict-many"):
        values = [row["texts_per_second"] for row in records if row["implementation"] == implementation]
        grouped[implementation] = {"median_texts_per_second": statistics.median(values), "values": values}
    grouped["speedup"] = grouped["vectorized-predict-many"]["median_texts_per_second"] / grouped["pre-vectorized-loop"]["median_texts_per_second"]
    output = {
        "source_commit_for_old_path": "855ca3d",
        "old_path_verified_by": "git show 855ca3d:src/sentimentops/api/app.py",
        "model_info": service.model_info,
        "texts": 300,
        "seed": 42,
        "batch_size": 20,
        "repetitions": 3,
        "measurement_layer": "ModelService; no HTTP or server process overhead",
        "records": records,
        "summary": grouped,
        "commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip(),
    }
    path = Path("evidence/phase7/batch20_before_after.json")
    path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
