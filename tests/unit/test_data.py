from pathlib import Path

import pytest

from sentimentops.data.prepare import load_rows, prepare_dataset, validate_rows


def test_validation_detects_conflicts_and_duplicates(tmp_path: Path):
    source = tmp_path / "data.csv"
    source.write_text("text,airline_sentiment\nSame text,positive\nSame   text,negative\n\n", encoding="utf-8")
    rows, columns = load_rows(source)
    result = validate_rows(rows, columns)
    assert result["duplicate_text_rows"] == 1
    assert result["conflicting_text_groups"] == 1


def test_invalid_label_is_rejected(tmp_path: Path):
    source = tmp_path / "data.csv"
    source.write_text("text,airline_sentiment\nhello,unknown\n", encoding="utf-8")
    with pytest.raises(ValueError):
        prepare_dataset(source, tmp_path / "out")
