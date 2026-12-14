import json
from pathlib import Path

import pytest

from app.models.incident import IncidentContext, LogEntry, MetricPoint

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(autouse=True)
def no_api_key(monkeypatch):
    """Every test runs in mock mode unless it opts in to a fake key."""
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


@pytest.fixture
def sample_context() -> IncidentContext:
    logs = json.loads((DATA_DIR / "sample_logs.json").read_text())
    metrics = json.loads((DATA_DIR / "sample_metrics.json").read_text())
    return IncidentContext(service="checkout-api", logs=logs, metrics=metrics)


def make_logs(levels_and_messages):
    return [
        LogEntry(timestamp=f"2026-09-11T10:00:{i:02d}Z", level=level, message=message)
        for i, (level, message) in enumerate(levels_and_messages)
    ]


def make_metrics(name, values):
    return [
        MetricPoint(name=name, value=value, timestamp=f"2026-09-11T10:00:{i:02d}Z")
        for i, value in enumerate(values)
    ]
