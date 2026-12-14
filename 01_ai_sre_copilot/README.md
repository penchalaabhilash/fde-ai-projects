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
- Similar historical incident found

Recommended action:
Validate connection pool saturation

Risk: MEDIUM
Automation: Human approval required
```

## How it works

```text
logs + metrics -> Analyzer -> LLM reasoning -> Decision rules -> RCA report
                  (code)      (or mock)        (code)
```

- **Analyzer** (`app/core/analyzer.py`): plain code that turns raw logs and metrics into evidence signals (error ratio, DB connection saturation, latency multiplier).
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

## Limitations

- **Mock mode is rules, not AI.** Without an API key the root cause comes from hardcoded logic.
- **Data is simulated.** The sample logs and metrics are synthetic, not from a real system.
- **"Similar historical incident" is a keyword match**, not retrieval. Real RAG over runbooks is not built yet.
- **Recommendations only.** Nothing executes remediation.
- **Tests cover mock mode and a stubbed OpenAI client.** A real OpenAI call has not been run yet.

## Roadmap

- [x] Unit tests for analyzer and risk rules, plus GitHub Actions
- [ ] RAG over markdown runbooks
- [ ] Real input adapter (Prometheus, Loki or Cloud Logging)
- [ ] More incident scenarios
- [ ] Real LLM run captured in the README
