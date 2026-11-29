from __future__ import annotations

import pytest

from sentimentops.gitops_validation import ReconciliationState, is_reconciled, wait_for_reconciliation


def state(**overrides) -> ReconciliationState:
    values = {
        "revision": "sha-new",
        "sync_status": "Synced",
        "health_status": "Healthy",
        "config_name": "sentimentops-api-config-v2",
        "config_value": "4999",
        "desired_replicas": 1,
        "ready_replicas": 1,
    }
    values.update(overrides)
    return ReconciliationState(**values)


def test_previous_healthy_revision_is_not_accepted():
    assert not is_reconciled(state(revision="sha-old"), expected_revision="sha-new", expected_config_name="sentimentops-api-config-v2", expected_config_value="4999")


def test_out_of_sync_state_is_not_accepted():
    assert not is_reconciled(state(sync_status="OutOfSync"), expected_revision="sha-new", expected_config_name="sentimentops-api-config-v2", expected_config_value="4999")


def test_unhealthy_state_is_not_accepted():
    assert not is_reconciled(state(health_status="Progressing"), expected_revision="sha-new", expected_config_name="sentimentops-api-config-v2", expected_config_value="4999")


def test_stale_configuration_is_not_accepted():
    assert not is_reconciled(state(config_value="5000"), expected_revision="sha-new", expected_config_name="sentimentops-api-config-v2", expected_config_value="4999")


def test_wait_reaches_success_after_observed_transition():
    observations = iter([state(revision="sha-old"), state()])
    clock_value = [0.0]

    def clock():
        return clock_value[0]

    def sleeper(seconds):
        clock_value[0] += seconds

    result = wait_for_reconciliation(
        lambda: next(observations),
        expected_revision="sha-new",
        expected_config_name="sentimentops-api-config-v2",
        expected_config_value="4999",
        clock=clock,
        sleeper=sleeper,
    )
    assert result.revision == "sha-new"


def test_timeout_is_reported():
    clock_value = [0.0]

    def clock():
        return clock_value[0]

    def sleeper(seconds):
        clock_value[0] += seconds

    with pytest.raises(TimeoutError, match="reconciliation timeout"):
        wait_for_reconciliation(
            lambda: state(revision="sha-old"),
            expected_revision="sha-new",
            expected_config_name="sentimentops-api-config-v2",
            expected_config_value="4999",
            timeout_seconds=10,
            poll_seconds=5,
            clock=clock,
            sleeper=sleeper,
        )


def test_rollback_state_is_accepted_after_revision_and_config_restore():
    restored = state(
        revision="sha-revert",
        config_name="sentimentops-api-config-v1",
        config_value="5000",
    )
    assert is_reconciled(
        restored,
        expected_revision="sha-revert",
        expected_config_name="sentimentops-api-config-v1",
        expected_config_value="5000",
    )
