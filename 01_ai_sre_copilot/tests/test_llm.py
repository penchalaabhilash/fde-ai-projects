import json
import sys
import types

from app.services.llm import _mock_reasoning, synthesize_root_cause


def test_mock_mode_when_no_api_key():
    signals = {"timeout_rate_increased": True, "connections_at_threshold": True, "latency_multiplier": 4.21, "similar_incident": "x"}
    result = synthesize_root_cause("svc", signals, [])
    assert result["mode"] == "mock"
    assert result["root_cause"] == "DB connection pool exhaustion"
    assert result["confidence"] == 95


def test_mock_confidence_ceiling_is_95_with_similar_incident():
    # 70 base + 20 (latency bonus cap) + 5 (similar incident) = 95. The 97 cap in the
    # source is currently unreachable, so 95 is the real ceiling.
    signals = {"timeout_rate_increased": True, "connections_at_threshold": True, "latency_multiplier": 50, "similar_incident": "x"}
    assert _mock_reasoning(signals)["confidence"] == 95


def test_mock_confidence_is_lower_without_similar_incident():
    signals = {"timeout_rate_increased": True, "connections_at_threshold": True, "latency_multiplier": 50, "similar_incident": None}
    assert _mock_reasoning(signals)["confidence"] == 90


def test_mock_timeouts_only_points_upstream():
    result = _mock_reasoning({"timeout_rate_increased": True})
    assert "Upstream" in result["root_cause"]
    assert result["confidence"] == 55


def test_mock_no_signals_is_low_confidence():
    result = _mock_reasoning({})
    assert result["confidence"] == 20
    assert "Insufficient" in result["root_cause"]


def _install_fake_openai(monkeypatch, payload):
    """Stub the openai package so live mode is exercised with no network and no cost."""
    captured = {}

    class FakeCompletions:
        def create(self, **kwargs):
            captured.update(kwargs)
            message = types.SimpleNamespace(content=json.dumps(payload))
            return types.SimpleNamespace(choices=[types.SimpleNamespace(message=message)])

    class FakeOpenAI:
        def __init__(self, api_key):
            captured["api_key"] = api_key
            self.chat = types.SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setitem(sys.modules, "openai", types.SimpleNamespace(OpenAI=FakeOpenAI))
    return captured


def test_live_mode_used_when_key_present(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    captured = _install_fake_openai(
        monkeypatch,
        {"root_cause": "Bad deploy", "confidence": 80, "recommended_action": "Rollback"},
    )
    result = synthesize_root_cause("svc", {"error_ratio": 0.5}, ["Connection timeout rate increased"])
    assert result == {"root_cause": "Bad deploy", "confidence": 80, "recommended_action": "Rollback", "mode": "llm"}
    assert captured["api_key"] == "sk-test"
    assert captured["response_format"] == {"type": "json_object"}


def test_live_mode_includes_runbook_excerpts_in_prompt(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    captured = _install_fake_openai(
        monkeypatch, {"root_cause": "x", "confidence": 50, "recommended_action": "y"}
    )
    synthesize_root_cause("svc", {}, [], runbook_context=["Pool runbook. Mitigation. Validate pool."])
    user_message = captured["messages"][1]["content"]
    assert "Pool runbook. Mitigation. Validate pool." in user_message


def test_live_mode_without_runbooks_says_none(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    captured = _install_fake_openai(
        monkeypatch, {"root_cause": "x", "confidence": 50, "recommended_action": "y"}
    )
    synthesize_root_cause("svc", {}, [])
    assert captured["messages"][1]["content"].rstrip().endswith("Runbook excerpts:\nnone")


def test_live_mode_clamps_out_of_range_confidence(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    _install_fake_openai(monkeypatch, {"root_cause": "x", "confidence": 250, "recommended_action": "y"})
    assert synthesize_root_cause("svc", {}, [])["confidence"] == 100
    _install_fake_openai(monkeypatch, {"root_cause": "x", "confidence": -10, "recommended_action": "y"})
    assert synthesize_root_cause("svc", {}, [])["confidence"] == 0


PLAN = {"title": "Bad deploy regression", "action": "Roll back the deployment.", "score": 9.6}


def test_mock_follows_runbook_plan_when_pool_rule_does_not_apply():
    result = _mock_reasoning({"timeout_rate_increased": True}, PLAN)
    assert result["root_cause"] == "Bad deploy regression"
    assert result["recommended_action"] == "Roll back the deployment."
    assert result["confidence"] == 59  # 50 + int(9.6)


def test_mock_runbook_confidence_is_capped_at_80():
    assert _mock_reasoning({}, {**PLAN, "score": 99})["confidence"] == 80


def test_mock_pool_rule_wins_over_runbook_plan():
    signals = {"timeout_rate_increased": True, "connections_at_threshold": True, "latency_multiplier": 4.21, "similar_incident": "x"}
    assert _mock_reasoning(signals, PLAN)["root_cause"] == "DB connection pool exhaustion"


def test_mock_without_plan_keeps_generic_fallbacks():
    assert "Upstream" in _mock_reasoning({"timeout_rate_increased": True}, None)["root_cause"]
    assert "Insufficient" in _mock_reasoning({}, None)["root_cause"]


def test_synthesize_passes_plan_to_mock():
    result = synthesize_root_cause("svc", {}, [], runbook_plan=PLAN)
    assert result["mode"] == "mock"
    assert result["root_cause"] == "Bad deploy regression"
