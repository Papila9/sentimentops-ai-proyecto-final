"""Reproducible, label-free drift checks for text inference windows."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

MIN_SAMPLE_SIZE = 30
LENGTH_BINS = (0, 20, 50, 100, 200, 500, 1_000, 5_000, float("inf"))
CONFIDENCE_BINS = (0, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)


def _distribution(values: list[float], bins: tuple[float, ...]) -> np.ndarray:
    counts, _ = np.histogram(values, bins=bins)
    return (counts + 1e-9) / (counts.sum() + len(counts) * 1e-9)


def _jsd(left: np.ndarray, right: np.ndarray) -> float:
    midpoint = (left + right) / 2
    return float((np.sum(left * np.log(left / midpoint)) + np.sum(right * np.log(right / midpoint))) / 2)


def _ks(left: list[float], right: list[float]) -> float:
    x = np.sort(np.asarray(left, dtype=float))
    y = np.sort(np.asarray(right, dtype=float))
    points = np.sort(np.unique(np.concatenate((x, y))))
    return float(np.max(np.abs(np.searchsorted(x, points, side="right") / len(x) - np.searchsorted(y, points, side="right") / len(y))))


def _categorical_distribution(values: list[str], categories: list[str]) -> np.ndarray:
    counts = np.asarray([values.count(category) for category in categories], dtype=float) + 1e-9
    return counts / counts.sum()


@dataclass(frozen=True)
class DriftReport:
    reference_size: int
    current_size: int
    minimum_sample_size_met: bool
    text_length_jsd: float
    text_length_ks: float
    prediction_distribution_jsd: float | None
    confidence_jsd: float | None
    drift_detected: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def detect_drift(
    reference_texts: list[str],
    current_texts: list[str],
    reference_labels: list[str] | None = None,
    current_labels: list[str] | None = None,
    reference_confidence: list[float] | None = None,
    current_confidence: list[float] | None = None,
    jsd_threshold: float = 0.1,
    ks_threshold: float = 0.2,
    min_sample_size: int = MIN_SAMPLE_SIZE,
) -> DriftReport:
    if not reference_texts or not current_texts:
        raise ValueError("reference and current windows must not be empty")
    if len(reference_texts) < min_sample_size or len(current_texts) < min_sample_size:
        return DriftReport(len(reference_texts), len(current_texts), False, 0.0, 0.0, None, None, False, "insufficient_sample")
    ref_lengths = [len(text) for text in reference_texts]
    cur_lengths = [len(text) for text in current_texts]
    length_jsd = _jsd(_distribution(ref_lengths, LENGTH_BINS), _distribution(cur_lengths, LENGTH_BINS))
    length_ks = _ks(ref_lengths, cur_lengths)
    prediction_jsd = None
    if reference_labels is not None and current_labels is not None:
        categories = sorted(set(reference_labels) | set(current_labels))
        prediction_jsd = _jsd(_categorical_distribution(reference_labels, categories), _categorical_distribution(current_labels, categories))
    confidence_jsd = None
    if reference_confidence is not None and current_confidence is not None:
        confidence_jsd = _jsd(_distribution(reference_confidence, CONFIDENCE_BINS), _distribution(current_confidence, CONFIDENCE_BINS))
    detected = length_jsd > jsd_threshold or length_ks > ks_threshold or (prediction_jsd is not None and prediction_jsd > jsd_threshold) or (confidence_jsd is not None and confidence_jsd > jsd_threshold)
    return DriftReport(len(reference_texts), len(current_texts), True, length_jsd, length_ks, prediction_jsd, confidence_jsd, detected, "threshold_exceeded" if detected else "within_threshold")

