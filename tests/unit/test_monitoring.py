from __future__ import annotations

import pytest

from sentimentops.monitoring.alerts import evaluate_alerts
from sentimentops.monitoring.drift import detect_drift
from sentimentops.monitoring.runtime import DriftMonitor
from sentimentops.monitoring.slo import evaluate_slo


def test_drift_reference_window_is_stable():
    texts = ["short synthetic message"] * 30
    report = detect_drift(texts, texts, ["positive"] * 30, ["positive"] * 30, [0.9] * 30, [0.9] * 30)
    assert report.minimum_sample_size_met
    assert not report.drift_detected


def test_drift_detects_controlled_long_text_change():
    reference = ["short message"] * 30
    current = ["x" * 800] * 30
    report = detect_drift(reference, current, ["positive"] * 30, ["negative"] * 30)
    assert report.drift_detected
    assert report.text_length_ks > 0.2


def test_drift_requires_minimum_sample_size():
    report = detect_drift(["a"] * 2, ["b"] * 2)
    assert not report.minimum_sample_size_met
    assert report.reason == "insufficient_sample"


def test_slo_uses_observed_samples_and_error_budget():
    report = evaluate_slo([10, 20, 30, 40], [200, 200, 422, 500])
    assert report.request_count == 4
    assert report.availability == pytest.approx(0.75)
    assert report.http_5xx_ratio == pytest.approx(0.25)
    assert not report.availability_ok
    assert not report.errors_ok


def test_alerts_include_model_slo_and_drift_conditions():
    slo = evaluate_slo([300] * 30, [500] * 30)
    drift = detect_drift(["a"] * 30, ["x" * 800] * 30)
    names = {alert["name"] for alert in evaluate_alerts(slo, model_ready=False, drift=drift)}
    assert {"ModelNotReady", "HighP95Latency", "HighHTTP5xx", "ServiceUnavailable", "DataDriftDetected"} <= names


def test_runtime_drift_monitor_publishes_stable_and_drifted_states():
    stable = DriftMonitor(enabled=True)
    for _ in range(30):
        stable_report = stable.observe("synthetic baseline message", 0.9)
    assert stable_report is not None
    assert not stable_report.drift_detected

    drifted = DriftMonitor(enabled=True)
    for _ in range(30):
        drift_report = drifted.observe("x" * 800, 0.9)
    assert drift_report is not None
    assert drift_report.drift_detected
    assert drift_report.text_length_ks > 0.2
