from typing import List

from pydantic import BaseModel


class LogEntry(BaseModel):
    timestamp: str
    level: str
    message: str


class MetricPoint(BaseModel):
    name: str
    value: float
    timestamp: str


class IncidentContext(BaseModel):
    service: str
    logs: List[LogEntry]
    metrics: List[MetricPoint]


class RCAResult(BaseModel):
    incident: str
    severity: str
    root_cause: str
    confidence: int
    evidence: List[str]
    recommended_action: str
    risk: str
    automation: str
    mode: str  # "llm" or "mock": which reasoning path produced this result
    sources: List[str] = []  # runbook sections retrieved for this incident, as "file.md#Section"

    def as_report(self) -> str:
        evidence_lines = "\n".join(f"- {item}" for item in self.evidence)
        return (
            f"INCIDENT: {self.incident}\n"
            f"SEVERITY: {self.severity}\n"
            f"ROOT CAUSE: {self.root_cause}\n"
            f"CONFIDENCE: {self.confidence}%\n\n"
            f"Evidence:\n{evidence_lines}\n\n"
            f"Recommended action:\n{self.recommended_action}\n\n"
            f"Risk: {self.risk}\n"
            f"Automation: {self.automation}"
            + (f"\n\nRunbook sources:\n" + "\n".join(f"- {s}" for s in self.sources) if self.sources else "")
        )
