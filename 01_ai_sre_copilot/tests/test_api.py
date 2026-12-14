import json

from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import DATA_DIR

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200


def test_analyze_sample_endpoint():
    response = client.post("/incidents/analyze/sample")
    assert response.status_code == 200
    body = response.json()
    assert body["severity"] == "SEV-1"
    assert body["root_cause"] == "DB connection pool exhaustion"
    assert body["mode"] == "mock"
    assert body["sources"][0].startswith("db_connection_pool_exhaustion.md#")


def test_analyze_endpoint_with_payload():
    payload = {
        "service": "checkout-api",
        "logs": json.loads((DATA_DIR / "sample_logs.json").read_text()),
        "metrics": json.loads((DATA_DIR / "sample_metrics.json").read_text()),
    }
    response = client.post("/incidents/analyze", json=payload)
    assert response.status_code == 200
    assert response.json()["risk"] == "MEDIUM"


def test_analyze_rejects_bad_payload():
    response = client.post("/incidents/analyze", json={"service": "x"})
    assert response.status_code == 422
