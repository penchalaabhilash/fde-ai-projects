from typing import List

from app.models.incident import LogEntry, MetricPoint

ERROR_KEYWORDS = ("error", "timeout", "exception", "refused", "exhausted", "failed")


def error_log_ratio(logs: List[LogEntry]) -> float:
    if not logs:
        return 0.0
    flagged = sum(
        1
        for log in logs
        if log.level.upper() in ("ERROR", "WARN")
        or any(keyword in log.message.lower() for keyword in ERROR_KEYWORDS)
    )
    return flagged / len(logs)


def metric_series(metrics: List[MetricPoint], name: str) -> List[float]:
    return [point.value for point in metrics if point.name == name]


def latency_multiplier(metrics: List[MetricPoint], metric_name: str = "latency_ms") -> float:
    series = metric_series(metrics, metric_name)
    if len(series) < 2:
        return 1.0
    baseline = series[0] or 1.0
    return round(max(series) / baseline, 2)
