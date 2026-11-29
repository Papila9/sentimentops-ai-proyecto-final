from pathlib import Path

from scripts.run_pipeline import read_processed


def test_synthetic_fixture_has_contract_columns():
    path = Path(__file__).parents[2] / "data" / "samples" / "synthetic_sentiment.csv"
    texts, labels = read_processed(path)
    assert len(texts) == len(labels) == 30
    assert set(labels) == {"negative", "neutral", "positive"}
