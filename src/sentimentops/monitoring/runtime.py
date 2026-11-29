"""Runtime drift monitor for bounded synthetic demonstration windows."""

from __future__ import annotations

from sentimentops.monitoring.drift import DriftReport, detect_drift
from sentimentops.monitoring.metrics import METRICS


class DriftMonitor:
    """Collect only aggregate inference features when explicitly enabled."""

    def __init__(self, enabled: bool = False, min_sample_size: int = 30) -> None:
        self.enabled = enabled
        self.min_sample_size = min_sample_size
        self.reference_texts = ["synthetic baseline message"] * min_sample_size
        self.reference_confidence = [0.9] * min_sample_size
        self.current_texts: list[str] = []
        self.current_confidence: list[float] = []
        self.last_report: DriftReport | None = None
        METRICS.set_drift(False, 0.0, 0.0, 0)

    def observe(self, text: str, confidence: float) -> DriftReport | None:
        if not self.enabled:
            return None
        self.current_texts.append(text)
        self.current_confidence.append(confidence)
        self.last_report = detect_drift(
            self.reference_texts,
            self.current_texts,
            reference_confidence=self.reference_confidence,
            current_confidence=self.current_confidence,
            min_sample_size=self.min_sample_size,
        )
        METRICS.set_drift(
            self.last_report.drift_detected,
            self.last_report.text_length_jsd,
            self.last_report.text_length_ks,
            self.last_report.current_size,
        )
        return self.last_report
