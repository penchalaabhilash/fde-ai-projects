from typing import Tuple


def classify_severity(signals: dict) -> str:
    """Rule-based severity. Deliberately not delegated to the LLM."""
    if signals.get("connections_at_threshold") and signals.get("latency_multiplier", 1) >= 3:
        return "SEV-1"
    if signals.get("timeout_rate_increased") or signals.get("connections_at_threshold"):
        return "SEV-2"
    return "SEV-3"


def classify_risk(recommended_action: str) -> Tuple[str, str]:
    """Maps an action to (risk_tier, automation_posture) using a fixed allowlist.

    The tier must stay predictable regardless of what the model says. Unknown actions
    default to human approval rather than auto-execution.
    """
    action = recommended_action.lower()

    high = ("rollback", "roll back", "revert", "failover", "fail over", "delete", "drop", "production db")
    medium = ("scale", "restart deployment", "validate connection pool", "increase pool")
    low = ("restart pod", "clear cache", "restart stateless")

    if any(marker in action for marker in high):
        return "HIGH", "Human only"
    if any(marker in action for marker in medium):
        return "MEDIUM", "Human approval required"
    if any(marker in action for marker in low):
        return "LOW", "Automatic"
    return "MEDIUM", "Human approval required"
