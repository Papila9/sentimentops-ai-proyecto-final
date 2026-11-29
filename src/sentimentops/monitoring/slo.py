"""SLI/SLO calculations from observed request samples."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass

import numpy as np


@dataclass(frozen=True)
class SLOReport:
    request_count: int
    p95_latency_ms: float | None
    availability: float | None
    http_5xx_ratio: float | None
    latency_ok: bool
    availability_ok: bool
    errors_ok: bool

    @property
    def error_budget_availability(self) -> float | None:
        return None if self.availability is None else max(0.0, 1.0 - self.availability)

    def to_dict(self) -> dict[str, float | int | bool | None]:
        return asdict(self) | {"error_budget_availability": self.error_budget_availability}


def evaluate_slo(latencies_ms: Iterable[float], status_codes: Iterable[int], latency_target_ms: float = 200.0, availability_target: float = 0.99, max_5xx_ratio: float = 0.01) -> SLOReport:
    latencies = np.asarray(list(latencies_ms), dtype=float)
    codes = np.asarray(list(status_codes), dtype=int)
    if len(latencies) != len(codes) or len(latencies) == 0:
        raise ValueError("latencies and status_codes must have the same non-zero length")
    p95 = float(np.percentile(latencies, 95))
    availability = float(np.mean((codes >= 200) & (codes < 500)))
    errors = float(np.mean((codes >= 500) & (codes <= 599)))
    return SLOReport(len(codes), p95, availability, errors, p95 <= latency_target_ms, availability >= availability_target, errors <= max_5xx_ratio)

