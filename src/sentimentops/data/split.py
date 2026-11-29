"""Deterministic grouped holdout and grouped cross-validation."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

from .prepare import normalize_text


def grouped_holdout(
    texts: Sequence[str], labels: Sequence[str], *, random_state: int = 42, test_size: float = 0.2
) -> tuple[np.ndarray, np.ndarray, dict[str, object]]:
    groups = np.asarray([normalize_text(text) for text in texts])
    y = np.asarray(labels)
    splitter = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=random_state)
    candidates = list(splitter.split(np.zeros(len(y)), y, groups))
    target = len(y) * test_size
    train_idx, test_idx = min(candidates, key=lambda pair: abs(len(pair[1]) - target))
    train_groups = set(groups[train_idx])
    test_groups = set(groups[test_idx])
    overlap = train_groups & test_groups
    if overlap:
        raise AssertionError(f"Grouped split leakage detected: {len(overlap)} groups")
    metadata = {
        "random_state": random_state,
        "requested_test_size": test_size,
        "actual_test_fraction": len(test_idx) / len(y),
        "train_rows": len(train_idx),
        "test_rows": len(test_idx),
        "train_groups": len(train_groups),
        "test_groups": len(test_groups),
        "group_overlap": len(overlap),
    }
    return train_idx, test_idx, metadata


def grouped_cv(groups: Sequence[str], *, random_state: int = 42, n_splits: int = 5) -> StratifiedGroupKFold:
    return StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=random_state)


def validate_cv_splits(
    texts: Sequence[str], labels: Sequence[str], groups: Sequence[str], *, random_state: int = 42, n_splits: int = 5
) -> list[dict[str, object]]:
    """Materialize CV evidence and fail if any fold leaks a group."""
    splitter = grouped_cv(groups, random_state=random_state, n_splits=n_splits)
    y = np.asarray(labels)
    group_array = np.asarray(groups)
    evidence: list[dict[str, object]] = []
    for fold, (train_idx, validation_idx) in enumerate(splitter.split(np.asarray(texts), y, group_array), start=1):
        train_groups = set(group_array[train_idx])
        validation_groups = set(group_array[validation_idx])
        overlap = train_groups & validation_groups
        if overlap:
            raise AssertionError(f"Cross-validation leakage detected in fold {fold}: {len(overlap)} groups")
        evidence.append(
            {
                "fold": fold,
                "train_rows": len(train_idx),
                "validation_rows": len(validation_idx),
                "train_groups": len(train_groups),
                "validation_groups": len(validation_groups),
                "group_overlap": len(overlap),
                "validation_class_counts": {
                    str(label): int(sum(y[validation_idx] == label)) for label in sorted(set(y))
                },
            }
        )
    return evidence
