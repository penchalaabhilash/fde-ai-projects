import pytest

from app.core.decision import classify_risk, classify_severity


@pytest.mark.parametrize(
    "signals, expected",
    [
        ({"connections_at_threshold": True, "latency_multiplier": 3}, "SEV-1"),
        ({"connections_at_threshold": True, "latency_multiplier": 4.21}, "SEV-1"),
        ({"connections_at_threshold": True, "latency_multiplier": 2.9}, "SEV-2"),
        ({"timeout_rate_increased": True, "latency_multiplier": 5}, "SEV-2"),
        ({"timeout_rate_increased": False, "connections_at_threshold": False}, "SEV-3"),
        ({}, "SEV-3"),
    ],
)
def test_severity_rules(signals, expected):
    assert classify_severity(signals) == expected


@pytest.mark.parametrize(
    "action",
    [
        "Rollback the last deployment",
        "Failover to the replica region",
        "Delete the stuck queue",
        "Drop the corrupted table",
        "Patch the production DB",
        "Roll back the deployment to the last known good version",
        "Fail over to the secondary region",
        "Revert the release",
    ],
)
def test_high_risk_actions_are_human_only(action):
    assert classify_risk(action) == ("HIGH", "Human only")


@pytest.mark.parametrize(
    "action",
    [
        "Scale the checkout deployment to 6 replicas",
        "Restart deployment checkout-api",
        "Validate connection pool saturation",
        "Increase pool size to 50",
    ],
)
def test_medium_risk_actions_need_approval(action):
    assert classify_risk(action) == ("MEDIUM", "Human approval required")


@pytest.mark.parametrize(
    "action",
    ["Restart pod checkout-api-7d9", "Clear cache on edge nodes", "Restart stateless workers"],
)
def test_low_risk_actions_are_automatic(action):
    assert classify_risk(action) == ("LOW", "Automatic")


def test_unknown_action_defaults_to_human_approval():
    assert classify_risk("Reticulate the splines") == ("MEDIUM", "Human approval required")


def test_high_wins_over_low_when_both_markers_present():
    # "restart pod" is LOW, "rollback" is HIGH. The safer (stricter) tier must win.
    assert classify_risk("Restart pod then rollback release")[0] == "HIGH"


def test_risk_matching_is_case_insensitive():
    assert classify_risk("ROLLBACK") == ("HIGH", "Human only")
