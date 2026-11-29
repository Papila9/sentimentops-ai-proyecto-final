"""Pure reconciliation predicates used by the GitOps scenario tests."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic, sleep


@dataclass(frozen=True)
class ReconciliationState:
    revision: str
    sync_status: str
    health_status: str
    config_name: str
    config_value: str
    desired_replicas: int
    ready_replicas: int


def is_reconciled(
    state: ReconciliationState,
    *,
    expected_revision: str,
    expected_config_name: str,
    expected_config_value: str,
    expected_replicas: int = 1,
) -> bool:
    """Return true only when Git, Argo CD, config and Pods agree."""
    return (
        state.revision == expected_revision
        and state.sync_status == "Synced"
        and state.health_status == "Healthy"
        and state.config_name == expected_config_name
        and state.config_value == expected_config_value
        and state.desired_replicas == expected_replicas
        and state.ready_replicas == expected_replicas
    )


def wait_for_reconciliation(
    observe: Callable[[], ReconciliationState],
    *,
    expected_revision: str,
    expected_config_name: str,
    expected_config_value: str,
    timeout_seconds: float = 180,
    poll_seconds: float = 5,
    clock: Callable[[], float] = monotonic,
    sleeper: Callable[[float], None] = sleep,
) -> ReconciliationState:
    """Poll until all desired state components match or raise TimeoutError."""
    deadline = clock() + timeout_seconds
    last_state: ReconciliationState | None = None
    while clock() <= deadline:
        last_state = observe()
        if is_reconciled(
            last_state,
            expected_revision=expected_revision,
            expected_config_name=expected_config_name,
            expected_config_value=expected_config_value,
        ):
            return last_state
        sleeper(poll_seconds)
    raise TimeoutError(f"GitOps reconciliation timeout; last state={last_state!r}")
