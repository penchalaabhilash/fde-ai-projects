from typing import List, Optional, Tuple

from app.core.retrieval import Hit, retrieve, top_runbook
from app.models.incident import IncidentContext
from app.utils.parser import error_log_ratio, latency_multiplier, metric_series

DB_CONNECTIONS_METRIC = "db_connections"
DB_CONNECTIONS_THRESHOLD = 0.9  # fraction of configured pool size
ERROR_RATIO_THRESHOLD = 0.3
LATENCY_MULTIPLIER_THRESHOLD = 2.0


def has_anomaly(signals: dict) -> bool:
    """True when at least one evidence signal fired. Runbooks are only consulted then, so a
    healthy service (or a log line crafted to look like a symptom) never selects a remediation."""
    return bool(
        signals.get("timeout_rate_increased")
        or signals.get("connections_at_threshold")
        or signals.get("latency_multiplier", 1) >= LATENCY_MULTIPLIER_THRESHOLD
    )


def runbook_hits(context: IncidentContext, k: int = 3) -> List[Hit]:
    """Runbook chunks most relevant to the incident's log messages."""
    query = " ".join(dict.fromkeys(log.message for log in context.logs))
    return retrieve(query, k=k)


def find_similar_incident(context: IncidentContext) -> Optional[str]:
    """Title of the best-matching runbook, or None when nothing clears the relevance cutoff."""
    return top_runbook(runbook_hits(context)) or None


def analyze(context: IncidentContext) -> Tuple[dict, List[str]]:
    """Deterministic signal extraction. Returns (signals, evidence_lines)."""
    evidence: List[str] = []

    err_ratio = error_log_ratio(context.logs)
    timeout_rate_increased = err_ratio >= ERROR_RATIO_THRESHOLD
    if timeout_rate_increased:
        evidence.append("Connection timeout rate increased")

    conn_series = metric_series(context.metrics, DB_CONNECTIONS_METRIC)
    connections_at_threshold = bool(conn_series) and max(conn_series) >= DB_CONNECTIONS_THRESHOLD
    if connections_at_threshold:
        evidence.append("DB connections reached threshold")

    lat_multiplier = latency_multiplier(context.metrics)
    if lat_multiplier >= LATENCY_MULTIPLIER_THRESHOLD:
        evidence.append(f"Latency increased {lat_multiplier}x")

    anomaly = (
        timeout_rate_increased
        or connections_at_threshold
        or lat_multiplier >= LATENCY_MULTIPLIER_THRESHOLD
    )
    similar = find_similar_incident(context) if anomaly else None
    if similar:
        evidence.append(f"Matched runbook: {similar}")

    signals = {
        "error_ratio": round(err_ratio, 2),
        "timeout_rate_increased": timeout_rate_increased,
        "connections_at_threshold": connections_at_threshold,
        "latency_multiplier": lat_multiplier,
        "similar_incident": similar,
        "anomaly": bool(anomaly),
    }
    return signals, evidence
