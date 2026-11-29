from pathlib import Path

import pytest

from sentimentops.data.prepare import sha256_file, validate_rows


def test_quality_counters_cover_null_empty_types_duplicates_and_conflicts():
    rows = [
        {"text": "Same text", "airline_sentiment": "positive"},
        {"text": " same   text ", "airline_sentiment": "negative"},
        {"text": None, "airline_sentiment": "neutral"},
        {"text": "", "airline_sentiment": "invalid"},
        {"text": 42, "airline_sentiment": "positive"},
    ]
    result = validate_rows(rows, ["text", "airline_sentiment"])
    assert result["null_text_rows"] == 1
    assert result["empty_text_rows"] == 1
    assert result["type_error_rows"] == 1
    assert result["invalid_label_rows"] == 1
    assert result["conflicting_text_groups"] >= 1


def test_sha256_is_reproducible(tmp_path: Path):
    path = tmp_path / "sample.txt"
    path.write_text("stable", encoding="utf-8")
    assert sha256_file(path) == sha256_file(path)


def test_missing_columns_are_reported():
    result = validate_rows([{"text": "hello"}], ["text"])
    assert result["required_columns_present"] is False


@pytest.mark.parametrize("label", ["", "mixed", "2"])
def test_invalid_labels_are_counted(label: str):
    result = validate_rows([{"text": "hello", "airline_sentiment": label}], ["text", "airline_sentiment"])
    assert result["invalid_label_rows"] == 1
