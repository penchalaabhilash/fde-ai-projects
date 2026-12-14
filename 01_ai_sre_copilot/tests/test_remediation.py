from app.core.remediation import investigate
from app.models.incident import IncidentContext
from tests.conftest import make_logs, make_metrics


def test_sample_incident_end_to_end(sample_context):
    result = investigate(sample_context)
    assert result.incident == "checkout-api failure"
    assert result.severity == "SEV-1"
    assert result.root_cause == "DB connection pool exhaustion"
    assert result.confidence == 95
    assert result.risk == "MEDIUM"
    assert result.automation == "Human approval required"
    assert result.mode == "mock"
    assert result.sources
    assert all(s.startswith("db_connection_pool_exhaustion.md#") for s in result.sources)


def test_no_signal_incident_reports_insufficient_evidence():
    context = IncidentContext(
        service="svc",
        logs=make_logs([("INFO", "ok")]),
        metrics=make_metrics("latency_ms", [100, 105]),
    )
    result = investigate(context)
    assert result.severity == "SEV-3"
    assert result.evidence == ["No strong evidence signals detected"]
    assert result.confidence == 20
    assert result.sources == []


def test_report_contains_all_sections(sample_context):
    report = investigate(sample_context).as_report()
    for fragment in ("INCIDENT:", "SEVERITY: SEV-1", "CONFIDENCE: 95%", "Evidence:", "Risk: MEDIUM", "Automation:", "Runbook sources:"):
        assert fragment in report
