from sentimentops.data.split import grouped_holdout


def test_grouped_split_has_zero_overlap():
    texts = ["A", "A", "B", "B", "C", "C", "D", "D", "E", "E", "F", "F", "G", "G", "H", "H", "I", "I", "J", "J"]
    labels = [
        "negative",
        "negative",
        "neutral",
        "neutral",
        "positive",
        "positive",
        "negative",
        "negative",
        "neutral",
        "neutral",
        "positive",
        "positive",
        "negative",
        "negative",
        "neutral",
        "neutral",
        "positive",
        "positive",
        "negative",
        "negative",
    ]
    train, test, metadata = grouped_holdout(texts, labels, test_size=0.2)
    assert set(train).isdisjoint(set(test))
    assert metadata["group_overlap"] == 0
