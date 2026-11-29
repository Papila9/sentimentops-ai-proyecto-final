"""Validate, normalize, and fingerprint the Twitter sentiment dataset."""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

ALLOWED_LABELS = ("negative", "neutral", "positive")
REQUIRED_COLUMNS = ("text", "airline_sentiment")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def normalize_text(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("text must be a string")
    return re.sub(r"\s+", " ", value.strip()).casefold()


def load_rows(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames or []
        missing = [column for column in REQUIRED_COLUMNS if column not in columns]
        if missing:
            raise ValueError(f"Missing required columns: {missing}")
        rows = [dict(row) for row in reader]
    return rows, columns


def _duplicates(values: list[tuple[str, ...]]) -> int:
    return len(values) - len(set(values))


def validate_rows(rows: list[dict[str, Any]], columns: list[str]) -> dict[str, Any]:
    raw_labels = [row.get("airline_sentiment") for row in rows]
    raw_texts = [row.get("text") for row in rows]
    type_error_rows = sum(not isinstance(value, str) for value in (*raw_labels, *raw_texts) if value is not None)
    null_text_rows = sum(value is None for value in raw_texts)
    null_label_rows = sum(value is None for value in raw_labels)
    labels = [value.strip().casefold() if isinstance(value, str) else "" for value in raw_labels]
    texts = [value.strip() if isinstance(value, str) else "" for value in raw_texts]
    groups = [normalize_text(text) for text in texts]
    label_by_group: dict[str, set[str]] = {}
    for group, label in zip(groups, labels):
        label_by_group.setdefault(group, set()).add(label)
    return {
        "rows": len(rows),
        "columns": columns,
        "required_columns_present": all(column in columns for column in REQUIRED_COLUMNS),
        "null_text_rows": null_text_rows,
        "null_label_rows": null_label_rows,
        "empty_text_rows": sum(isinstance(value, str) and not value.strip() for value in raw_texts),
        "null_or_empty_text": null_text_rows + sum(not text for text in texts),
        "type_error_rows": type_error_rows,
        "invalid_label_rows": sum(label not in ALLOWED_LABELS for label in labels),
        "class_counts": dict(Counter(labels)),
        "duplicate_text_rows": _duplicates([(group,) for group in groups]),
        "conflicting_text_groups": sum(len(values) > 1 for values in label_by_group.values()),
        "text_group_count": len(set(groups)),
    }


def prepare_dataset(source: Path, output_dir: Path) -> dict[str, Any]:
    rows, columns = load_rows(source)
    before = validate_rows(rows, columns)
    if before["null_or_empty_text"] or before["invalid_label_rows"] or before["type_error_rows"]:
        raise ValueError(f"Dataset validation failed: {before}")
    cleaned = [
        {"text": row["text"].strip(), "airline_sentiment": row["airline_sentiment"].strip().casefold()} for row in rows
    ]
    output_dir.mkdir(parents=True, exist_ok=True)
    processed = output_dir / "Tweets_clean.csv"
    with processed.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(REQUIRED_COLUMNS))
        writer.writeheader()
        writer.writerows(cleaned)
    after = validate_rows(cleaned, list(REQUIRED_COLUMNS))
    manifest = {
        "source": {"path": source.name, "sha256": sha256_file(source), "rows": len(rows)},
        "processed": {"path": processed.name, "sha256": sha256_file(processed), "rows": len(cleaned)},
        "allowed_labels": list(ALLOWED_LABELS),
        "normalization": "strip text; casefold labels; group key collapses repeated whitespace and case",
        "before_validation": before,
        "after_validation": after,
        "license_declared": "CC BY-NC-SA 4.0; verify before redistribution",
        "publisher_checksum_available": False,
    }
    manifest_path = output_dir / "dataset_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest
