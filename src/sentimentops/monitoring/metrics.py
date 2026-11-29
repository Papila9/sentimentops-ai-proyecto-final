"""Prometheus metrics with bounded label cardinality."""

from __future__ import annotations

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, generate_latest


class MetricsRegistry:
    """Thread-safe Prometheus collectors isolated from the process default registry."""

    def __init__(self) -> None:
        self._create_collectors()

    def _create_collectors(self) -> None:
        self.registry = CollectorRegistry()
        self.http_requests = Counter(
            "sentimentops_http_requests",
            "Total HTTP requests.",
            ("method", "endpoint", "status"),
            registry=self.registry,
        )
        self.http_request_duration = Histogram(
            "sentimentops_http_request_duration_seconds",
            "HTTP request duration.",
            ("method", "endpoint"),
            registry=self.registry,
        )
        self.http_errors = Counter(
            "sentimentops_http_errors",
            "HTTP 5xx responses.",
            ("method", "endpoint", "status"),
            registry=self.registry,
        )
        self.predictions = Counter(
            "sentimentops_predictions",
            "Predictions by model label.",
            ("label",),
            registry=self.registry,
        )
        self.inference_duration = Histogram(
            "sentimentops_inference_duration_seconds",
            "Model inference duration.",
            ("endpoint",),
            registry=self.registry,
        )
        self.model_ready = Gauge(
            "sentimentops_model_ready",
            "Whether the loaded model is ready (1/0).",
            registry=self.registry,
        )
        self.data_drift_detected = Gauge("sentimentops_data_drift_detected", "Whether the observed text window has drifted.", registry=self.registry)
        self.data_drift_jsd = Gauge("sentimentops_data_drift_jsd", "Jensen-Shannon divergence for the observed text window.", registry=self.registry)
        self.data_drift_ks = Gauge("sentimentops_data_drift_ks", "Kolmogorov-Smirnov statistic for text lengths.", registry=self.registry)
        self.data_drift_sample_size = Gauge("sentimentops_data_drift_sample_size", "Current observations in the drift window.", registry=self.registry)

    def reset(self) -> None:
        """Reset the isolated registry for test isolation."""
        self._create_collectors()

    def inc(self, name: str, labels: dict[str, str] | None = None) -> None:
        collector = {
            "sentimentops_http_requests_total": self.http_requests,
            "sentimentops_http_errors_total": self.http_errors,
            "sentimentops_predictions_total": self.predictions,
        }[name]
        if labels:
            collector.labels(**labels).inc()
        else:
            collector.inc()

    def observe(self, name: str, value: float, labels: dict[str, str] | None = None) -> None:
        collector = {
            "sentimentops_http_request_duration_seconds": self.http_request_duration,
            "sentimentops_inference_duration_seconds": self.inference_duration,
        }[name]
        if labels:
            collector.labels(**labels).observe(value)
        else:
            collector.observe(value)

    def set_gauge(self, name: str, value: float) -> None:
        if name != "sentimentops_model_ready":
            raise KeyError(name)
        self.model_ready.set(value)

    def render(self) -> str:
        return generate_latest(self.registry).decode("utf-8")

    def set_drift(self, detected: bool, jsd: float, ks: float, sample_size: int) -> None:
        self.data_drift_detected.set(float(detected))
        self.data_drift_jsd.set(jsd)
        self.data_drift_ks.set(ks)
        self.data_drift_sample_size.set(sample_size)


METRICS = MetricsRegistry()
