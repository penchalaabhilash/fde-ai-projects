from app.core.analyzer import analyze, has_anomaly, runbook_hits
from app.core.decision import classify_risk, classify_severity
from app.core.retrieval import runbook_plan
from app.models.incident import IncidentContext, RCAResult
from app.services.llm import synthesize_root_cause


def investigate(context: IncidentContext) -> RCAResult:
    """Evidence extraction -> root-cause reasoning (LLM or mock) -> severity and risk rules."""
    signals, evidence = analyze(context)
    hits = runbook_hits(context) if has_anomaly(signals) else []
    reasoning = synthesize_root_cause(
        context.service,
        signals,
        evidence,
        runbook_context=[hit.chunk.text for hit in hits],
        runbook_plan=runbook_plan(hits),
    )

    severity = classify_severity(signals)
    risk, automation = classify_risk(reasoning["recommended_action"])

    return RCAResult(
        incident=f"{context.service} failure",
        severity=severity,
        root_cause=reasoning["root_cause"],
        confidence=reasoning["confidence"],
        evidence=evidence or ["No strong evidence signals detected"],
        recommended_action=reasoning["recommended_action"],
        risk=risk,
        automation=automation,
        mode=reasoning["mode"],
        sources=[hit.chunk.source for hit in hits],
    )
