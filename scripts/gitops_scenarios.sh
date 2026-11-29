#!/usr/bin/env bash
set -Eeuo pipefail

scenario="${1:?scenario is required: initial, drift, or rollback}"
namespace="${SENTIMENTOPS_NAMESPACE:-sentimentops-demo}"
application="${SENTIMENTOPS_APPLICATION:-sentimentops-ai-demo}"
evidence_dir="${SENTIMENTOPS_EVIDENCE_DIR:-evidence/phase5}"
mkdir -p "$evidence_dir"

wait_for_healthy() {
  kubectl wait --for=jsonpath='{.status.sync.status}'=Synced --timeout=180s "application/$application" -n argocd
  kubectl wait --for=jsonpath='{.status.health.status}'=Healthy --timeout=180s "application/$application" -n argocd
}

initial() {
  wait_for_healthy
  kubectl get application,pods,deployments,services -n "$namespace" -o wide > "$evidence_dir/scenario-a-state.txt"
  curl --fail --silent "http://127.0.0.1:18000/health" > "$evidence_dir/scenario-a-health.json"
  curl --fail --silent "http://127.0.0.1:18000/ready" > "$evidence_dir/scenario-a-ready.json"
  printf '%s\n' '{"scenario":"A","passed":true,"criterion":"Synced, Healthy, health and readiness successful"}' > "$evidence_dir/scenario-a-result.json"
}

revision() {
  wait_for_healthy
  initial_revision=$(git rev-parse HEAD)
  python - <<'PY'
from pathlib import Path

path = Path("gitops/base/configmap.yaml")
text = path.read_text(encoding="utf-8")
if 'MAX_TEXT_LENGTH: "4999"' in text:
    raise SystemExit("scenario B fixture already present")
path.write_text(text.replace('MAX_TEXT_LENGTH: "5000"', 'MAX_TEXT_LENGTH: "4999"'), encoding="utf-8")
PY
  git config user.name "github-actions[bot]"
  git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
  git add gitops/base/configmap.yaml
  git commit -m "test: exercise GitOps versioned update [skip ci]"
  updated_revision=$(git rev-parse HEAD)
  git push origin "HEAD:${GITHUB_REF_NAME:-main}"
  sleep 10
  wait_for_healthy
  sync_revision=$(kubectl get application "$application" -n argocd -o jsonpath='{.status.sync.revision}')
  effective_value=$(kubectl get configmap sentimentops-api-config -n "$namespace" -o jsonpath='{.data.MAX_TEXT_LENGTH}')
  curl --fail --silent "http://127.0.0.1:18000/health" > "$evidence_dir/scenario-b-health.json"
  printf '{"scenario":"B","initial_revision":"%s","updated_revision":"%s","reconciled_revision":"%s","effective_max_text_length":"%s","passed":%s}\n' "$initial_revision" "$updated_revision" "$sync_revision" "$effective_value" "$([[ "$updated_revision" == "$sync_revision" && "$effective_value" == "4999" ]] && echo true || echo false)" > "$evidence_dir/scenario-b-result.json"
  test "$updated_revision" = "$sync_revision"
  test "$effective_value" = "4999"
}

drift() {
  before=$(kubectl get deployment sentimentops-api -n "$namespace" -o jsonpath='{.spec.replicas}')
  started=$(date +%s)
  kubectl scale deployment sentimentops-api --replicas=2 -n "$namespace"
  for _ in $(seq 1 36); do
    desired=$(kubectl get deployment sentimentops-api -n "$namespace" -o jsonpath='{.spec.replicas}')
    if [[ "$desired" == "1" ]]; then
      elapsed=$(( $(date +%s) - started ))
      printf '{"scenario":"C","initial_replicas":%s,"restored_replicas":%s,"reconciliation_seconds":%s,"passed":true}\n' "$before" "$desired" "$elapsed" > "$evidence_dir/scenario-c-result.json"
      kubectl get deployment sentimentops-api -n "$namespace" -o yaml > "$evidence_dir/scenario-c-deployment.yaml"
      return 0
    fi
    sleep 5
  done
  kubectl get deployment sentimentops-api -n "$namespace" -o yaml > "$evidence_dir/scenario-c-deployment-failed.yaml"
  echo 'self-heal timeout' >&2
  return 1
}

rollback() {
  git config user.name "github-actions[bot]"
  git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
  git pull --ff-only origin "${GITHUB_REF_NAME:-main}"
  original=$(git rev-parse HEAD)
  forward=$(python -c "import json; print(json.load(open('$evidence_dir/scenario-b-result.json'))['updated_revision'])")
  git revert --no-edit "$forward"
  restored=$(git rev-parse HEAD)
  git push origin "HEAD:${GITHUB_REF_NAME:-main}"
  sleep 10
  wait_for_healthy
  effective_value=$(kubectl get configmap sentimentops-api-config -n "$namespace" -o jsonpath='{.data.MAX_TEXT_LENGTH}')
  curl --fail --silent "http://127.0.0.1:18000/health" > "$evidence_dir/scenario-d-health.json"
  printf '{"scenario":"D","initial_revision":"%s","forward_revision":"%s","restored_revision":"%s","effective_max_text_length":"%s","passed":%s}\n' "$original" "$forward" "$restored" "$effective_value" "$([[ "$effective_value" == "5000" ]] && echo true || echo false)" > "$evidence_dir/scenario-d-result.json"
  test "$effective_value" = "5000"
}

case "$scenario" in
  initial) initial ;;
  revision) revision ;;
  drift) drift ;;
  rollback) rollback ;;
  *) echo "unknown scenario: $scenario" >&2; exit 2 ;;
esac
