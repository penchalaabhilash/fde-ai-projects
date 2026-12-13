from fastapi import FastAPI

from app.api.incident import router as incident_router

app = FastAPI(
    title="AI SRE Copilot",
    description="Takes logs and metrics for an incident and returns an evidence-backed RCA.",
    version="0.1.0",
)
app.include_router(incident_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
