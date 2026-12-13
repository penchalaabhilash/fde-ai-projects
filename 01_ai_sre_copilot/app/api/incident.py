import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

from app.core.remediation import investigate
from app.models.incident import IncidentContext, RCAResult

router = APIRouter(prefix="/incidents", tags=["incidents"])

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@router.post("/analyze", response_model=RCAResult)
def analyze_incident(context: IncidentContext) -> RCAResult:
    return investigate(context)


@router.post("/analyze/sample", response_model=RCAResult)
def analyze_sample_incident(service: str = "checkout-api") -> RCAResult:
    """Runs the pipeline on the bundled sample logs and metrics."""
    try:
        logs = json.loads((DATA_DIR / "sample_logs.json").read_text())
        metrics = json.loads((DATA_DIR / "sample_metrics.json").read_text())
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=f"Sample data missing: {exc}") from exc
    return investigate(IncidentContext(service=service, logs=logs, metrics=metrics))
