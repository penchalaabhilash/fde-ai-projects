import pytest

from app.core.analyzer import (
    has_anomaly,
    DB_CONNECTIONS_THRESHOLD,
    ERROR_RATIO_THRESHOLD,
    LATENCY_MULTIPLIER_THRESHOLD,
    analyze,
    find_similar_incident,
)
from app.models.incident import IncidentContext
from tests.conftest import make_logs, make_metrics


def ctx(logs=(), metrics=()):
    return IncidentContext(service="svc", logs=make_logs(logs), metrics=list(metrics))


def test_thresholds_are_the_documented_values():
    assert DB_CONNECTIONS_THRESHOLD == 0.9
    assert ERROR_RATIO_THRESHOLD == 0.3
    assert LATENCY_MULTIPLIER_THRESHOLD == 2.0


def test_sample_incident_triggers_every_signal(sample_context):
    signals, evidence = analyze(sample_context)
    assert signals["timeout_rate_increased"] is True
    assert signals["connections_at_threshold"] is True
    assert signals["latency_multiplier"] == 4.21
    assert signals["similar_incident"] == "DB connection pool exhaustion"
    assert "Connection timeout rate increased" in evidence
    assert "DB connections reached threshold" in evidence
    assert "Latency increased 4.21x" in evidence
    assert "Matched runbook: DB connection pool exhaustion" in evidence


def test_healthy_service_produces_no_evidence():
    signals, evidence = analyze(
        ctx(
            logs=[("INFO", "ok"), ("INFO", "ok")],
            metrics=make_metrics("latency_ms", [100, 110]) + make_metrics("db_connections", [0.4, 0.5]),
        )
    )
    assert evidence == []
    assert signals["timeout_rate_increased"] is False
    assert signals["connections_at_threshold"] is False
    assert signals["similar_incident"] is None


@pytest.mark.parametrize(
    "value, expected",
    [(0.89, False), (0.9, True), (0.95, True)],
)
def test_db_connection_threshold_boundary(value, expected):
    signals, _ = analyze(ctx(metrics=make_metrics("db_connections", [0.5, value])))
    assert signals["connections_at_threshold"] is expected


@pytest.mark.parametrize(
    "error_count, expected",
    [(2, False), (3, True)],  # 2 of 10 = 0.2, 3 of 10 = 0.3
)
def test_error_ratio_threshold_boundary(error_count, expected):
    logs = [("ERROR", "x")] * error_count + [("INFO", "ok")] * (10 - error_count)
    signals, _ = analyze(ctx(logs=logs))
    assert signals["timeout_rate_increased"] is expected


@pytest.mark.parametrize(
    "last, flagged",
    [(199, False), (200, True)],  # baseline 100, threshold 2.0x
)
def test_latency_threshold_boundary(last, flagged):
    _, evidence = analyze(ctx(metrics=make_metrics("latency_ms", [100, last])))
    assert any(line.startswith("Latency increased") for line in evidence) is flagged


def test_no_db_metric_means_not_at_threshold():
    signals, _ = analyze(ctx(metrics=make_metrics("latency_ms", [100, 120])))
    assert signals["connections_at_threshold"] is False


def test_find_similar_incident_matches_runbook_case_insensitively():
    context = ctx(logs=[("ERROR", "DB Connection Pool exhausted, connection timeout waiting for db pool")])
    assert find_similar_incident(context) == "DB connection pool exhaustion"


def test_find_similar_incident_none_when_nothing_relevant():
    assert find_similar_incident(ctx(logs=[("INFO", "healthy")])) is None


@pytest.mark.parametrize(
    "signals, expected",
    [
        ({}, False),
        ({"timeout_rate_increased": True}, True),
        ({"connections_at_threshold": True}, True),
        ({"latency_multiplier": 2.0}, True),
        ({"latency_multiplier": 1.99}, False),
    ],
)
def test_has_anomaly(signals, expected):
    assert has_anomaly(signals) is expected


def test_healthy_logs_do_not_match_a_runbook_even_with_symptom_words():
    # "slow query" and "cache hit" overlap runbook vocabulary but no anomaly signal fired.
    signals, evidence = analyze(
        ctx(
            logs=[("INFO", "cache hit"), ("INFO", "request ok"), ("WARN", "slow query 120ms"), ("INFO", "request ok")] + [("INFO", "ok")] * 4,
            metrics=make_metrics("latency_ms", [100, 120]),
        )
    )
    assert signals["anomaly"] is False
    assert signals["similar_incident"] is None
    assert evidence == []
