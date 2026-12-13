from typing import List, Optional, Tuple

from app.models.incident import IncidentContext
from app.utils.parser import error_log_ratio, latency_multiplier, metric_series

# Keyword stub standing in for a real historical-incident index (RAG is a later milestone).
KNOWN_INCIDENTS = {
    "db connection pool exhaustion": ["db_connections", "connection pool", "pool exhausted"],
}

DB_CONNECTIONS_METRIC = "db_connections"
DB_CONNECTIONS_THRESHOLD = 0.9  # fraction of configured pool size
ERROR_RATIO_THRESHOLD = 0.3
LATENCY_MULTIPLIER_THRESHOLD = 2.0


def find_similar_incident(context: IncidentContext) -> Optional[str]:
    haystack = " ".join(log.message.lower() for log in context.logs)
    for name, keywords in KNOWN_INCIDENTS.items():
        if any(keyword in haystack for keyword in keywords):
            return name
    return None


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

    similar = find_similar_incident(context)
    if similar:
        evidence.append("Similar historical incident found")

    signals = {
        "error_ratio": round(err_ratio, 2),
        "timeout_rate_increased": timeout_rate_increased,
        "connections_at_threshold": connections_at_threshold,
        "latency_multiplier": lat_multiplier,
        "similar_incident": similar,
    }
    return signals, evidence
