"""Deterministic alert rules; delivery is delegated to Prometheus in deployment."""

from __future__ import annotations

from typing import Any

from sentimentops.monitoring.drift import DriftReport
from sentimentops.monitoring.slo import SLOReport


def evaluate_alerts(slo: SLOReport, model_ready: bool, drift: DriftReport | None = None) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    if not model_ready:
        alerts.append({"name": "ModelNotReady", "severity": "critical", "action": "stop traffic and inspect model artifact"})
    if not slo.latency_ok:
        alerts.append({"name": "HighP95Latency", "severity": "warning", "action": "inspect latency histogram and capacity"})
    if not slo.errors_ok:
        alerts.append({"name": "HighHTTP5xx", "severity": "critical", "action": "inspect logs and rollback if required"})
    if not slo.availability_ok:
        alerts.append({"name": "ServiceUnavailable", "severity": "critical", "action": "follow availability runbook"})
    if drift is not None and drift.drift_detected:
        alerts.append({"name": "DataDriftDetected", "severity": "warning", "action": "review data window; do not infer accuracy loss without labels"})
    return alerts

