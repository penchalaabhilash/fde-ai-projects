"""Run the RCA pipeline on the bundled sample incident, without starting the API server.

Usage (from 01_ai_sre_copilot/): python -m scripts.simulate_incident
"""
import json
from pathlib import Path

from app.core.remediation import investigate
from app.models.incident import IncidentContext

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def main() -> None:
    logs = json.loads((DATA_DIR / "sample_logs.json").read_text())
    metrics = json.loads((DATA_DIR / "sample_metrics.json").read_text())
    result = investigate(IncidentContext(service="checkout-api", logs=logs, metrics=metrics))
    print(result.as_report())
    print(f"\n[reasoning mode: {result.mode}]")


if __name__ == "__main__":
    main()
