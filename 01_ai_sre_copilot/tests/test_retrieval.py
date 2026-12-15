import pytest

from app.core.retrieval import Index, MIN_SCORE, load_chunks, retrieve, runbook_plan, tokenize, top_runbook
from tests.conftest import DATA_DIR

RUNBOOK_DIR = DATA_DIR.parent / "runbooks"


def test_tokenize_lowercases_and_drops_stopwords():
    assert tokenize("The DB is at 90% capacity") == ["db", "90", "capacity"]


def test_every_runbook_is_chunked_into_sections():
    chunks = load_chunks(RUNBOOK_DIR)
    runbooks = {c.runbook for c in chunks}
    assert len(runbooks) >= 5
    sections = {c.section for c in chunks}
    assert {"Symptoms", "Diagnosis", "Mitigation"} <= sections
    assert all("#" in c.source and c.source.endswith(c.section) for c in chunks)


@pytest.mark.parametrize(
    "query, expected_runbook",
    [
        ("connection timeout waiting for db pool, pool exhausted, request refused", "DB connection pool exhaustion"),
        ("container OOMKilled CrashLoopBackOff out of memory heap", "Pod crash loop from out-of-memory kills"),
        ("errors began right after the deployment finished, new exceptions, health check failed", "Bad deploy regression"),
        ("redis connection refused, cache miss storm, eviction warnings", "Cache failure and stampede"),
        ("timeout calling payment provider, retry and backoff warnings", "Upstream dependency timeouts"),
    ],
)
def test_each_scenario_retrieves_its_runbook_first(query, expected_runbook):
    hits = retrieve(query)
    assert hits, "expected at least one hit"
    assert top_runbook(hits) == expected_runbook


def test_irrelevant_query_returns_nothing():
    assert retrieve("user login succeeded for request id 123") == []
    assert top_runbook([]) == ""


def test_empty_query_returns_nothing():
    assert retrieve("") == []


def test_hits_are_sorted_by_score_and_respect_k():
    hits = retrieve("connection pool exhausted timeout db", k=2)
    assert len(hits) <= 2
    assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)
    assert all(h.score >= MIN_SCORE for h in hits)


def test_runbook_dir_env_override(monkeypatch, tmp_path):
    # The score cutoff is absolute, so use a realistic corpus: bundled runbooks plus one custom file.
    for path in RUNBOOK_DIR.glob("*.md"):
        (tmp_path / path.name).write_text(path.read_text())
    (tmp_path / "custom.md").write_text("# Custom failure\n\n## Symptoms\n- kraken tentacle detected in rack\n")
    monkeypatch.setenv("RUNBOOK_DIR", str(tmp_path))
    hits = retrieve("kraken tentacle detected rack")
    assert hits and hits[0].chunk.source == "custom.md#Symptoms"
    assert hits[0].chunk.runbook == "Custom failure"


def test_empty_runbook_dir_is_safe(tmp_path):
    assert Index(load_chunks(tmp_path)).search("anything") == []


def test_runbook_plan_returns_title_and_first_mitigation():
    hits = retrieve("container OOMKilled CrashLoopBackOff out of memory heap")
    plan = runbook_plan(hits)
    assert plan["title"] == "Pod crash loop from out-of-memory kills"
    assert plan["action"].startswith("Restart pod")
    assert plan["score"] == hits[0].score


def test_runbook_plan_is_none_without_hits():
    assert runbook_plan([]) is None
