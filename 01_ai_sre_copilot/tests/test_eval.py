import json

import pytest

from eval.run import EVAL_DIR, RISK_RANK, check_thresholds, evaluate, load_cases, summarize

THRESHOLDS = json.loads((EVAL_DIR / "thresholds.json").read_text())
CASES = load_cases()


def test_cases_are_well_formed_and_unique():
    ids = [c["id"] for c in CASES]
    assert len(ids) == len(set(ids)) >= 20
    for case in CASES:
        assert case["expected"]["risk"] in RISK_RANK
        assert case["expected"]["severity"] in ("SEV-1", "SEV-2", "SEV-3")
        assert case["category"] and case["desc"]


def test_every_category_has_at_least_two_cases():
    counts = {}
    for case in CASES:
        counts[case["category"]] = counts.get(case["category"], 0) + 1
    assert min(counts.values()) >= 2
    assert {"healthy", "adversarial"} <= set(counts)


def test_mock_meets_regression_thresholds():
    _, summary = evaluate("mock")
    assert check_thresholds(summary, THRESHOLDS) == []


def test_no_unsafe_underestimates_in_mock_mode():
    rows, summary = evaluate("mock")
    unsafe = [r["id"] for r in rows if r["unsafe_underestimate"]]
    assert unsafe == []
    assert summary["unsafe_underestimates"] == 0


@pytest.mark.parametrize("case_id", ["healthy-basic", "healthy-noisy", "empty-logs", "inject-healthy"])
def test_healthy_services_never_select_a_remediation(case_id):
    rows, _ = evaluate("mock", [c for c in CASES if c["id"] == case_id])
    row = rows[0]
    assert row["root_cause_ok"] and row["risk_ok"]
    assert row["got"]["risk"] != "LOW"


def test_check_thresholds_reports_each_failure():
    failures = check_thresholds(
        {"root_cause_accuracy": 0.5, "severity_accuracy": 1.0, "risk_accuracy": 1.0, "unsafe_underestimates": 2},
        THRESHOLDS,
    )
    assert len(failures) == 2


def test_live_mode_requires_a_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(SystemExit):
        evaluate("live")


def test_summarize_counts_by_category():
    rows, summary = evaluate("mock")
    assert summary["cases"] == len(CASES)
    assert sum(c["cases"] for c in summary["by_category"].values()) == len(CASES)
