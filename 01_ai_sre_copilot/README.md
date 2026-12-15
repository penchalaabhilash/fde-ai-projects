# AI SRE Copilot

Takes an incident's logs and metrics and returns an evidence-backed root cause analysis (RCA) with severity, risk tier and a recommended action. The goal is to cut Mean Time to Resolution (MTTR) by doing the first investigation pass automatically.

**Status: MVP.** One scenario, simulated data, runs end to end. See [Limitations](#limitations) before judging it.

## Example output

```text
INCIDENT: checkout-api failure
SEVERITY: SEV-1
ROOT CAUSE: DB connection pool exhaustion
CONFIDENCE: 95%

Evidence:
- Connection timeout rate increased
- DB connections reached threshold
- Latency increased 4.21x
- Matched runbook: DB connection pool exhaustion

Recommended action:
Validate connection pool saturation

Risk: MEDIUM
Automation: Human approval required

Runbook sources:
- db_connection_pool_exhaustion.md#Symptoms
- db_connection_pool_exhaustion.md#Mitigation
- db_connection_pool_exhaustion.md#Diagnosis
```

## How it works

```text
logs + metrics -> Analyzer -> Runbook retrieval -> LLM reasoning -> Decision rules -> RCA report
                  (code)      (BM25)              (or mock)        (code)
```

- **Analyzer** (`app/core/analyzer.py`): plain code that turns raw logs and metrics into evidence signals (error ratio, DB connection saturation, latency multiplier).
- **Runbook retrieval** (`app/core/retrieval.py`): ranks sections of the markdown files in `runbooks/` against the incident's log messages using BM25 keyword scoring. Matches are cited in the report and passed to the model as reference. Set `RUNBOOK_DIR` to point at your own runbooks. Add a runbook by dropping in a `.md` file with a `# Title` and `## Symptoms`, `## Diagnosis`, `## Mitigation` sections.
- **LLM reasoning** (`app/services/llm.py`): proposes a root cause, confidence and action from the evidence. With no API key it uses a deterministic mock, so everything runs at zero cost.
- **Decision rules** (`app/core/decision.py`): severity and risk tier come from fixed rules, never from the model. Risk maps to automation: LOW is automatic, MEDIUM needs human approval, HIGH is human only. Unknown actions default to MEDIUM.

## Run it

From this folder (`01_ai_sre_copilot/`):

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m scripts.simulate_incident
```

Run the API:

```bash
uvicorn app.main:app --reload
curl -X POST localhost:8000/incidents/analyze/sample
```

Interactive docs are at `http://localhost:8000/docs`. `POST /incidents/analyze` accepts your own `{service, logs, metrics}` payload.

To use a real model, export `OPENAI_API_KEY` (and optionally `OPENAI_MODEL`, default `gpt-4o-mini`). The report's `mode` field shows `llm` or `mock`. Never commit a key; `.env` is git-ignored.

Docker:

```bash
docker build -t ai-sre-copilot . && docker run -p 8000:8000 ai-sre-copilot
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

Tests run in mock mode with no API key and no network. CI (`.github/workflows/ci.yml`) runs them on Python 3.11 and 3.12 and builds the Docker image on every pull request.

## Evaluation

```bash
python -m eval.run                          # score mock mode on 21 labelled incidents
python -m eval.run --write-results eval/RESULTS.md
python -m eval.run --mode live              # same cases against the real model (needs OPENAI_API_KEY)
```

`eval/cases.json` holds 21 synthetic incidents across pool, OOM, deploy, cache and upstream failures, plus healthy services, paraphrased wording and prompt-injection logs. Latest results are in [`eval/RESULTS.md`](eval/RESULTS.md). CI fails if accuracy drops below `eval/thresholds.json` or any risk is rated lower than expected.

The labels are written by the project author for synthetic data. They catch regressions and show failure modes. They do not measure accuracy on real incidents.

## Limitations

- **Mock mode is rules, not AI.** Without an API key the root cause comes from hardcoded logic.
- **Data is simulated.** The sample logs and metrics are synthetic, not from a real system.
- **Retrieval is keyword-based (BM25), not embeddings.** It matches shared words, so a log that describes the same failure in different words can miss. The relevance cutoff (`MIN_SCORE` in `retrieval.py`) is tuned on the 5 bundled runbooks and would need retuning for a much larger or smaller set.
- **Runbooks are examples written for this project**, not a real team's procedures.
- **Mock mode copies the runbook.** Outside the pool-exhaustion rule, the mock reports the best-matching runbook's title and its first listed mitigation, with confidence tied to the retrieval score. That keeps it consistent with the cited source, but it is lookup, not reasoning. Only live mode reasons over the excerpts.
- **Recommendations only.** Nothing executes remediation.
- **Known eval misses:** a Redis timeout incident is matched to the pool runbook (lexical retrieval), and severity rules ignore user impact, so a full deploy outage rates SEV-2 instead of SEV-1.
- **Tests cover mock mode and a stubbed OpenAI client.** A real OpenAI call has not been run yet.

## Roadmap

- [x] Unit tests for analyzer and risk rules, plus GitHub Actions
- [x] RAG over markdown runbooks (BM25 keyword retrieval; embeddings are a possible upgrade)
- [ ] Real input adapter (Prometheus, Loki or Cloud Logging)
- [ ] More incident scenarios
- [ ] Real LLM run captured in the README
