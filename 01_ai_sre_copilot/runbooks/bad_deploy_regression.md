# Bad deploy regression

## Symptoms
- Error rate and latency jump within minutes of a deployment finishing.
- Logs show new exceptions, failed health checks or schema mismatches that were absent before the release.
- The problem affects every replica running the new version, not one host.

## Diagnosis
- Line up the incident start time with the deployment timeline.
- Diff the release for config, dependency and schema changes.
- Compare error signatures between the old and new versions.

## Mitigation
- Roll back the deployment to the last known good version, with human approval.
- Pause further rollouts until the cause is identified.
