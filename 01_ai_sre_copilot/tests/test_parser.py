from app.utils.parser import error_log_ratio, latency_multiplier, metric_series
from tests.conftest import make_logs, make_metrics


def test_error_ratio_empty_logs_is_zero():
    assert error_log_ratio([]) == 0.0


def test_error_ratio_counts_error_levels_and_keywords():
    logs = make_logs(
        [
            ("INFO", "request ok"),
            ("ERROR", "boom"),
            ("INFO", "connection timeout to db"),
            ("INFO", "all good"),
        ]
    )
    assert error_log_ratio(logs) == 0.5


def test_metric_series_filters_by_name():
    metrics = make_metrics("latency_ms", [100, 200]) + make_metrics("db_connections", [0.5])
    assert metric_series(metrics, "latency_ms") == [100, 200]


def test_latency_multiplier_needs_two_points():
    assert latency_multiplier(make_metrics("latency_ms", [100])) == 1.0
    assert latency_multiplier([]) == 1.0


def test_latency_multiplier_is_max_over_first():
    assert latency_multiplier(make_metrics("latency_ms", [100, 250, 400, 300])) == 4.0


def test_latency_multiplier_zero_baseline_does_not_divide_by_zero():
    assert latency_multiplier(make_metrics("latency_ms", [0, 50])) == 50.0
