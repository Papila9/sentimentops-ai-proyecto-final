#!/usr/bin/env bash
set -Eeuo pipefail

scenario="${1:?scenario is required: initial, drift, or rollback}"
namespace="${SENTIMENTOPS_NAMESPACE:-sentimentops-demo}"
application="${SENTIMENTOPS_APPLICATION:-sentimentops-ai-demo}"
evidence_dir="${SENTIMENTOPS_EVIDENCE_DIR:-evidence/phase5}"
client_image="curlimages/curl:8.10.1"
service_url="http://sentimentops-api.${namespace}.svc.cluster.local:8000"
mkdir -p "$evidence_dir"

wait_for_healthy() {
  kubectl wait --for=jsonpath='{.status.sync.status}'=Synced --timeout=180s "application/$application" -n argocd
  kubectl wait --for=jsonpath='{.status.health.status}'=Healthy --timeout=180s "application/$application" -n argocd
}

state_is_reconciled() {
  PYTHONPATH="${GITHUB_WORKSPACE:-$(pwd)}/src${PYTHONPATH:+:$PYTHONPATH}" python - "$@" <<'PY'
import sys

from sentimentops.gitops_validation import ReconciliationState, is_reconciled

(
    expected_revision,
    expected_config_name,
    expected_config_value,
    revision,
    sync_status,
    health_status,
    config_value,
    desired_replicas,
    ready_replicas,
) = sys.argv[1:]
state = ReconciliationState(
    revision=revision,
    sync_status=sync_status,
    health_status=health_status,
    config_name=expected_config_name,
    config_value=config_value,
    desired_replicas=int(desired_replicas or 0),
    ready_replicas=int(ready_replicas or 0),
)
raise SystemExit(
    0
    if is_reconciled(
        state,
        expected_revision=expected_revision,
        expected_config_name=expected_config_name,
        expected_config_value=expected_config_value,
    )
    else 1
)
PY
}

wait_for_revision() {
  expected_revision="$1"
  expected_config_name="$2"
  expected_config_value="$3"
  for _ in $(seq 1 36); do
    sync_revision=$(kubectl get application "$application" -n argocd -o jsonpath='{.status.sync.revision}')
    sync_status=$(kubectl get application "$application" -n argocd -o jsonpath='{.status.sync.status}')
    health_status=$(kubectl get application "$application" -n argocd -o jsonpath='{.status.health.status}')
    config_value=$(kubectl get configmap "$expected_config_name" -n "$namespace" -o jsonpath='{.data.MAX_TEXT_LENGTH}' 2>/dev/null || true)
    desired_replicas=$(kubectl get deployment sentimentops-api -n "$namespace" -o jsonpath='{.spec.replicas}' 2>/dev/null || true)
    ready_replicas=$(kubectl get deployment sentimentops-api -n "$namespace" -o jsonpath='{.status.readyReplicas}' 2>/dev/null || true)
    if state_is_reconciled "$expected_revision" "$expected_config_name" "$expected_config_value" "$sync_revision" "$sync_status" "$health_status" "$config_value" "$desired_replicas" "$ready_replicas"; then
      return 0
    fi
    sleep 5
  done
  echo "timed out waiting for revision $expected_revision" >&2
  return 1
}

wait_for_endpoints() {
  for _ in $(seq 1 36); do
    ready=$(kubectl get endpointslice -n "$namespace" -l kubernetes.io/service-name=sentimentops-api -o jsonpath='{range .items[*].endpoints[*]}{.conditions.ready}{"\n"}{end}' 2>/dev/null | grep -c '^true$' || true)
    if [[ "$ready" -ge 1 ]]; then
      return 0
    fi
    sleep 5
  done
  echo 'no ready EndpointSlice found' >&2
  return 1
}

http_status() {
  mode="$1"
  expected="$2"
  pod="gitops-http-$RANDOM"
  case "$mode" in
    health)
      command="curl --silent --show-error --retry 4 --retry-connrefused --retry-delay 1 --connect-timeout 3 --max-time 10 --output /dev/null --write-out '%{http_code}' ${service_url}/health"
      ;;
    ready)
      command="curl --silent --show-error --retry 4 --retry-connrefused --retry-delay 1 --connect-timeout 3 --max-time 10 --output /dev/null --write-out '%{http_code}' ${service_url}/ready"
      ;;
    predict)
      command="printf '{\"text\":\"great service\"}' | curl --silent --show-error --retry 4 --retry-connrefused --retry-delay 1 --connect-timeout 3 --max-time 10 --output /dev/null --write-out '%{http_code}' -H 'Content-Type: application/json' -d @- ${service_url}/predict"
      ;;
    limit-5000)
      command="{ printf '{\"text\":\"'; head -c 5000 /dev/zero | tr '\\0' x; printf '\"}'; } | curl --silent --show-error --retry 4 --retry-connrefused --retry-delay 1 --connect-timeout 3 --max-time 10 --output /dev/null --write-out '%{http_code}' -H 'Content-Type: application/json' -d @- ${service_url}/predict"
      ;;
    *)
      echo "unknown HTTP mode: $mode" >&2
      return 2
      ;;
  esac
  kubectl run "$pod" -n "$namespace" --image="$client_image" --restart=Never --command -- sh -c "$command" >/dev/null
  if ! kubectl wait --for=jsonpath='{.status.phase}'=Succeeded --timeout=30s "pod/$pod" -n "$namespace" >/dev/null; then
    kubectl describe pod "$pod" -n "$namespace" >&2 || true
    kubectl delete pod "$pod" -n "$namespace" --ignore-not-found >/dev/null
    return 1
  fi
  actual=$(kubectl logs "$pod" -n "$namespace" | tail -n 1 | tr -d '\r')
  kubectl delete pod "$pod" -n "$namespace" --ignore-not-found >/dev/null
  printf '%s\n' "$actual"
  test "$actual" = "$expected"
}

initial() {
  wait_for_revision "$(git rev-parse HEAD)" sentimentops-api-config-v1 5000
  kubectl get application,pods,deployments,services -n "$namespace" -o wide > "$evidence_dir/scenario-a-state.txt"
  wait_for_endpoints
  http_status health 200 > "$evidence_dir/scenario-a-health-status.txt"
  http_status ready 200 > "$evidence_dir/scenario-a-ready-status.txt"
  http_status predict 200 > "$evidence_dir/scenario-a-predict-status.txt"
  printf '%s\n' '{"scenario":"A","passed":true,"criterion":"Synced, Healthy, health and readiness successful"}' > "$evidence_dir/scenario-a-result.json"
}

revision() {
  wait_for_healthy
  initial_revision=$(git rev-parse HEAD)
  python - <<'PY'
from pathlib import Path

path = Path("gitops/base/configmap.yaml")
text = path.read_text(encoding="utf-8")
if 'MAX_TEXT_LENGTH: "4999"' in text or 'sentimentops-api-config-v2' in text:
    raise SystemExit("scenario B fixture already present")
path.write_text(
    text.replace('sentimentops-api-config-v1', 'sentimentops-api-config-v2').replace(
        'MAX_TEXT_LENGTH: "5000"', 'MAX_TEXT_LENGTH: "4999"'
    ),
    encoding="utf-8",
)
deployment = Path("gitops/base/deployment.yaml")
deployment.write_text(
    deployment.read_text(encoding="utf-8").replace(
        'sentimentops-api-config-v1', 'sentimentops-api-config-v2'
    ),
    encoding="utf-8",
)
PY
  git config user.name "github-actions[bot]"
  git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
  git add gitops/base/configmap.yaml gitops/base/deployment.yaml
  git commit -m "test: exercise GitOps versioned update [skip ci]"
  updated_revision=$(git rev-parse HEAD)
  git push origin "HEAD:${GITHUB_REF_NAME:-main}"
  kubectl annotate application "$application" -n argocd argocd.argoproj.io/refresh=hard --overwrite
  sleep 10
  wait_for_revision "$updated_revision" sentimentops-api-config-v2 4999
  sync_revision=$(kubectl get application "$application" -n argocd -o jsonpath='{.status.sync.revision}')
  effective_value=$(kubectl get configmap sentimentops-api-config-v2 -n "$namespace" -o jsonpath='{.data.MAX_TEXT_LENGTH}')
  wait_for_endpoints
  http_status=$(http_status limit-5000 422)
  test "$http_status" = "422"
  http_status health 200 > "$evidence_dir/scenario-b-health-status.txt"
  http_status ready 200 > "$evidence_dir/scenario-b-ready-status.txt"
  printf '{"scenario":"B","initial_revision":"%s","updated_revision":"%s","reconciled_revision":"%s","effective_max_text_length":"%s","http_status_for_5000_chars":"%s","passed":%s}\n' "$initial_revision" "$updated_revision" "$sync_revision" "$effective_value" "$http_status" "$([[ "$updated_revision" == "$sync_revision" && "$effective_value" == "4999" && "$http_status" == "422" ]] && echo true || echo false)" > "$evidence_dir/scenario-b-result.json"
  test "$updated_revision" = "$sync_revision"
  test "$effective_value" = "4999"
  test "$http_status" = "422"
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
  git commit --amend -m "Revert GitOps versioned update [skip ci]"
  restored=$(git rev-parse HEAD)
  git push origin "HEAD:${GITHUB_REF_NAME:-main}"
  kubectl annotate application "$application" -n argocd argocd.argoproj.io/refresh=hard --overwrite
  sleep 10
  wait_for_revision "$restored" sentimentops-api-config-v1 5000
  effective_value=$(kubectl get configmap sentimentops-api-config-v1 -n "$namespace" -o jsonpath='{.data.MAX_TEXT_LENGTH}')
  wait_for_endpoints
  http_status=$(http_status limit-5000 200)
  test "$http_status" = "200"
  http_status health 200 > "$evidence_dir/scenario-d-health-status.txt"
  http_status ready 200 > "$evidence_dir/scenario-d-ready-status.txt"
  printf '{"scenario":"D","initial_revision":"%s","forward_revision":"%s","restored_revision":"%s","effective_max_text_length":"%s","http_status_for_5000_chars":"%s","passed":%s}\n' "$original" "$forward" "$restored" "$effective_value" "$http_status" "$([[ "$effective_value" == "5000" && "$http_status" == "200" ]] && echo true || echo false)" > "$evidence_dir/scenario-d-result.json"
  test "$effective_value" = "5000"
  test "$http_status" = "200"
}

case "$scenario" in
  initial) initial ;;
  revision) revision ;;
  drift) drift ;;
  rollback) rollback ;;
  *) echo "unknown scenario: $scenario" >&2; exit 2 ;;
esac
