from sentimentops.data.split import grouped_holdout, validate_cv_splits


def rows():
    texts = [f"{label} example {i}" for label in ("negative", "neutral", "positive") for i in range(10)]
    labels = [label for label in ("negative", "neutral", "positive") for _ in range(10)]
    groups = [text for text in texts]
    return texts, labels, groups


def test_grouped_split_is_reproducible_and_disjoint():
    texts, labels, _ = rows()
    first = grouped_holdout(texts, labels)
    second = grouped_holdout(texts, labels)
    assert first[0].tolist() == second[0].tolist()
    assert first[1].tolist() == second[1].tolist()
    assert first[2]["group_overlap"] == 0


def test_grouped_cv_has_no_overlap_and_preserves_classes():
    texts, labels, groups = rows()
    evidence = validate_cv_splits(texts, labels, groups)
    assert len(evidence) == 5
    assert all(item["group_overlap"] == 0 for item in evidence)
    assert all(set(item["validation_class_counts"]) == {"negative", "neutral", "positive"} for item in evidence)
