import json
import os
from typing import List, Optional

SYSTEM_PROMPT = (
    "You are an SRE root-cause-analysis assistant. Given a service name and observed "
    "evidence signals, respond with strict JSON only, matching this shape: "
    '{"root_cause": string, "confidence": integer 0-100, "recommended_action": string}. '
    "Base the root cause only on the evidence given. Do not invent evidence. "
    "Runbook excerpts may be supplied as reference: use them only where they match the evidence, "
    "and prefer actions the runbook lists."
)


def _mock_reasoning(signals: dict, runbook_plan: Optional[dict] = None) -> dict:
    """Deterministic stand-in for the LLM, used when no API key is configured.

    Order: the pool-exhaustion rule, then the best-matching runbook (so the answer agrees
    with the cited source), then the generic timeout rule, then "insufficient evidence".
    """
    if signals.get("connections_at_threshold") and signals.get("timeout_rate_increased"):
        confidence = 70 + min(20, int(signals.get("latency_multiplier", 1) * 5))
        confidence += 5 if signals.get("similar_incident") else 0
        return {
            "root_cause": "DB connection pool exhaustion",
            "confidence": min(confidence, 97),
            "recommended_action": "Validate connection pool saturation",
        }
    if runbook_plan:
        return {
            "root_cause": runbook_plan["title"],
            "confidence": min(80, 50 + int(runbook_plan["score"])),
            "recommended_action": runbook_plan["action"],
        }
    if signals.get("timeout_rate_increased"):
        return {
            "root_cause": "Upstream dependency latency or timeouts",
            "confidence": 55,
            "recommended_action": "Inspect upstream dependency health and retry/backoff config",
        }
    return {
        "root_cause": "Insufficient evidence for a confident root cause",
        "confidence": 20,
        "recommended_action": "Collect additional logs and metrics before acting",
    }


def synthesize_root_cause(
    service: str,
    signals: dict,
    evidence: List[str],
    runbook_context: Optional[List[str]] = None,
    runbook_plan: Optional[dict] = None,
) -> dict:
    """Returns {root_cause, confidence, recommended_action, mode}.

    Calls OpenAI when OPENAI_API_KEY is set, otherwise uses deterministic mock reasoning
    so the pipeline runs end to end at zero cost.
    """
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        result = _mock_reasoning(signals, runbook_plan)
        result["mode"] = "mock"
        return result

    from openai import OpenAI  # lazy import: only needed in live mode

    runbook_text = "\n---\n".join(runbook_context) if runbook_context else "none"

    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Service: {service}\nSignals: {json.dumps(signals)}\nEvidence: {evidence}\n"
                    f"Runbook excerpts:\n{runbook_text}"
                ),
            },
        ],
    )
    result = json.loads(response.choices[0].message.content)
    result["confidence"] = max(0, min(100, int(result["confidence"])))
    result["mode"] = "llm"
    return result
