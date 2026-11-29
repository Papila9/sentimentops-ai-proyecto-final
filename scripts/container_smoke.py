"""Run synthetic HTTP smoke tests against a running container."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def call(url: str, method: str = "GET", payload: dict | None = None) -> tuple[int, dict]:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(url, method=method, data=body, headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read())
    except HTTPError as error:
        return error.code, json.loads(error.read())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--expected-hash", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    checks: dict[str, object] = {}
    status, body = call(f"{base}/health")
    checks["health"] = {"status": status, "ok": status == 200 and body.get("status") == "ok"}
    status, body = call(f"{base}/ready")
    checks["ready"] = {"status": status, "ok": status == 200 and body.get("status") == "ready"}
    status, body = call(f"{base}/model/info")
    checks["model_info"] = {
        "status": status,
        "ok": status == 200 and body.get("artifact_sha256") == args.expected_hash,
        "version": body.get("version"),
    }
    status, body = call(f"{base}/predict", "POST", {"text": "great synthetic service"})
    checks["predict"] = {"status": status, "ok": status == 200 and 0 <= body.get("predicted_probability", -1) <= 1}
    status, body = call(f"{base}/predict/batch", "POST", {"texts": ["great synthetic service", "bad synthetic delay"]})
    checks["batch"] = {"status": status, "ok": status == 200 and len(body.get("predictions", [])) == 2}
    status, _ = call(f"{base}/predict", "POST", {"text": "   "})
    checks["blank_rejected"] = {"status": status, "ok": status == 422}
    status, _ = call(f"{base}/predict/batch", "POST", {"texts": ["x"] * 33})
    checks["oversized_batch_rejected"] = {"status": status, "ok": status == 422}
    report = {"checks": checks, "passed": all(item["ok"] for item in checks.values())}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
