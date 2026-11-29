#!/usr/bin/env bash
set -euo pipefail

url="${1:?service URL is required}"
count="${2:-30}"
text="${3:-synthetic baseline message}"

payload=$(printf '{"text":"%s"}' "$text")
for _ in $(seq 1 "$count"); do
  curl --fail --silent --show-error --max-time 5 \
    -H "X-Request-ID: observability-traffic-${RANDOM}" \
    -H 'Content-Type: application/json' \
    --data "$payload" \
    "$url/predict" >/dev/null
done
