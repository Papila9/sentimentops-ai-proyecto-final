"""Measure HTTP latency and throughput using synthetic text only."""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

TEXTS = ("great synthetic service", "bad synthetic delay", "neutral synthetic update")


def request(url: str, text: str) -> tuple[float, int]:
    body = json.dumps({"text": text}).encode("utf-8")
    started = time.perf_counter()
    try:
        with urlopen(Request(url, data=body, headers={"Content-Type": "application/json"}), timeout=10) as response:
            response.read()
            return (time.perf_counter() - started) * 1_000, response.status
    except (HTTPError, URLError):
        return (time.perf_counter() - started) * 1_000, 599


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, round((len(ordered) - 1) * fraction))
    return ordered[index]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000/predict")
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--warmup", type=int, default=10)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    for index in range(args.warmup):
        request(args.url, TEXTS[index % len(TEXTS)])
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.concurrency) as executor:
        results = list(executor.map(lambda i: request(args.url, TEXTS[i % len(TEXTS)]), range(args.requests)))
    elapsed = time.perf_counter() - started
    latencies = [latency for latency, _ in results]
    successes = sum(status < 400 for _, status in results)
    report = {
        "requests": args.requests,
        "concurrency": args.concurrency,
        "warmup": args.warmup,
        "latency_ms": {
            "p50": percentile(latencies, 0.50),
            "p95": percentile(latencies, 0.95),
            "p99": percentile(latencies, 0.99),
        },
        "throughput_requests_per_second": args.requests / elapsed,
        "error_rate": 1 - successes / args.requests,
        "availability_observed": successes / args.requests,
        "url": args.url,
        "text_source": "synthetic constants; no request bodies persisted",
        "targets": {"p95_ms": 200, "availability": 0.99, "max_5xx_rate": 0.01},
    }
    payload = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
