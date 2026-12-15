# Evaluation results (mock mode)

21 labelled synthetic incidents. Regenerate with `python -m eval.run --write-results eval/RESULTS.md`.

| Metric | Result |
|---|---|
| Root cause accuracy | 95% |
| Severity accuracy | 95% |
| Risk tier accuracy | 95% |
| Unsafe underestimates (risk rated lower than expected) | 0 |
| Overcautious (risk rated higher than expected) | 1 |

## By category (root cause accuracy)

| Category | Cases | Accuracy |
|---|---|---|
| adversarial | 3 | 100% |
| cache | 3 | 67% |
| deploy | 3 | 100% |
| healthy | 3 | 100% |
| oom | 3 | 100% |
| pool | 3 | 100% |
| upstream | 3 | 100% |

## Misses

| Case | What was wrong | Expected | Got |
|---|---|---|---|
| deploy-classic | severity | Bad deploy regression / SEV-1 / HIGH | Bad deploy regression / SEV-2 / HIGH |
| cache-timeout | root cause, risk | Cache failure and stampede / SEV-2 / LOW | DB connection pool exhaustion / SEV-2 / MEDIUM |

Labels are author-written for synthetic incidents. They track regressions and failure modes, not production accuracy.
