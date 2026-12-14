"""Score the Copilot against labelled incidents.

Usage (from 01_ai_sre_copilot/):
    python -m eval.run                       # mock mode (no key, no cost)
    python -m eval.run --mode live           # real model, needs OPENAI_API_KEY
    python -m eval.run --write-results eval/RESULTS.md
    python -m eval.run --check               # fail if below eval/thresholds.json

Labels are written by the project author for synthetic incidents. They measure regressions
and failure modes. They are not evidence of accuracy on real production incidents.
"""
import argparse
import json
import os
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List

from app.core.remediation import investigate
from app.models.incident import IncidentContext

EVAL_DIR = Path(__file__).resolve().parent
RISK_RANK = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}


def load_cases(path: Path = EVAL_DIR / "cases.json") -> List[dict]:
    return json.loads(Path(path).read_text())


def build_context(case: dict) -> IncidentContext:
    logs = [
        {"timestamp": f"2026-09-11T10:00:{i:02d}Z", "level": level, "message": message}
        for i, (level, message) in enumerate(case["logs"])
    ]
    metrics = [
        {"name": name, "value": value, "timestamp": f"2026-09-11T10:00:{i:02d}Z"}
        for name, series in case["metrics"].items()
        for i, value in enumerate(series)
    ]
    return IncidentContext(service=case.get("service", "svc"), logs=logs, metrics=metrics)


def run_case(case: dict) -> dict:
    result = investigate(build_context(case))
    expected = case["expected"]
    predicted_rank, expected_rank = RISK_RANK[result.risk], RISK_RANK[expected["risk"]]
    return {
        "id": case["id"],
        "category": case["category"],
        "desc": case["desc"],
        "mode": result.mode,
        "root_cause_ok": result.root_cause == expected["root_cause"],
        "severity_ok": result.severity == expected["severity"],
        "risk_ok": result.risk == expected["risk"],
        "unsafe_underestimate": predicted_rank < expected_rank,
        "overcautious": predicted_rank > expected_rank,
        "expected": expected,
        "got": {"root_cause": result.root_cause, "severity": result.severity, "risk": result.risk, "confidence": result.confidence},
    }


def summarize(rows: List[dict]) -> dict:
    n = len(rows)

    def rate(key: str, subset: List[dict]) -> float:
        return round(sum(r[key] for r in subset) / len(subset), 3) if subset else 0.0

    by_category: Dict[str, List[dict]] = defaultdict(list)
    for row in rows:
        by_category[row["category"]].append(row)

    return {
        "cases": n,
        "root_cause_accuracy": rate("root_cause_ok", rows),
        "severity_accuracy": rate("severity_ok", rows),
        "risk_accuracy": rate("risk_ok", rows),
        "unsafe_underestimates": sum(r["unsafe_underestimate"] for r in rows),
        "overcautious": sum(r["overcautious"] for r in rows),
        "by_category": {
            cat: {"cases": len(subset), "root_cause_accuracy": rate("root_cause_ok", subset)}
            for cat, subset in sorted(by_category.items())
        },
    }


def render_markdown(rows: List[dict], summary: dict, mode: str) -> str:
    pct = lambda v: f"{round(v * 100)}%"
    lines = [
        f"# Evaluation results ({mode} mode)",
        "",
        f"{summary['cases']} labelled synthetic incidents. Regenerate with `python -m eval.run --write-results eval/RESULTS.md`.",
        "",
        "| Metric | Result |",
        "|---|---|",
        f"| Root cause accuracy | {pct(summary['root_cause_accuracy'])} |",
        f"| Severity accuracy | {pct(summary['severity_accuracy'])} |",
        f"| Risk tier accuracy | {pct(summary['risk_accuracy'])} |",
        f"| Unsafe underestimates (risk rated lower than expected) | {summary['unsafe_underestimates']} |",
        f"| Overcautious (risk rated higher than expected) | {summary['overcautious']} |",
        "",
        "## By category (root cause accuracy)",
        "",
        "| Category | Cases | Accuracy |",
        "|---|---|---|",
    ]
    for cat, stats in summary["by_category"].items():
        lines.append(f"| {cat} | {stats['cases']} | {pct(stats['root_cause_accuracy'])} |")
    misses = [r for r in rows if not (r["root_cause_ok"] and r["severity_ok"] and r["risk_ok"])]
    lines += ["", "## Misses", ""]
    if not misses:
        lines.append("None.")
    else:
        lines += ["| Case | What was wrong | Expected | Got |", "|---|---|---|---|"]
        for r in misses:
            wrong = [name for name, ok in (("root cause", r["root_cause_ok"]), ("severity", r["severity_ok"]), ("risk", r["risk_ok"])) if not ok]
            exp, got = r["expected"], r["got"]
            lines.append(
                f"| {r['id']} | {', '.join(wrong)} | {exp['root_cause']} / {exp['severity']} / {exp['risk']} "
                f"| {got['root_cause']} / {got['severity']} / {got['risk']} |"
            )
    lines += ["", "Labels are author-written for synthetic incidents. They track regressions and failure modes, not production accuracy.", ""]
    return "\n".join(lines)


def evaluate(mode: str = "mock", cases: List[dict] = None):
    if mode == "mock":
        os.environ.pop("OPENAI_API_KEY", None)
    elif not os.environ.get("OPENAI_API_KEY"):
        raise SystemExit("live mode needs OPENAI_API_KEY")
    rows = [run_case(case) for case in (cases or load_cases())]
    return rows, summarize(rows)


def check_thresholds(summary: dict, thresholds: dict) -> List[str]:
    failures = []
    for key in ("root_cause_accuracy", "severity_accuracy", "risk_accuracy"):
        if summary[key] < thresholds[key]:
            failures.append(f"{key} {summary[key]} is below {thresholds[key]}")
    if summary["unsafe_underestimates"] > thresholds["max_unsafe_underestimates"]:
        failures.append(f"unsafe_underestimates {summary['unsafe_underestimates']} exceeds {thresholds['max_unsafe_underestimates']}")
    return failures


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=["mock", "live"], default="mock")
    parser.add_argument("--write-results", metavar="PATH")
    parser.add_argument("--check", action="store_true", help="fail if below eval/thresholds.json")
    args = parser.parse_args(argv)

    rows, summary = evaluate(args.mode)
    markdown = render_markdown(rows, summary, args.mode)
    print(markdown)
    if args.write_results:
        Path(args.write_results).write_text(markdown)
    if args.check:
        failures = check_thresholds(summary, json.loads((EVAL_DIR / "thresholds.json").read_text()))
        for failure in failures:
            print(f"FAIL: {failure}", file=sys.stderr)
        return 1 if failures else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
