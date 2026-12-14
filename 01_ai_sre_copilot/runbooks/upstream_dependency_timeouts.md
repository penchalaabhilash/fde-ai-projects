# Upstream dependency timeouts

## Symptoms
- Logs show timeouts calling a downstream or third-party service, with retries and backoff warnings.
- Error rate rises while the database and resource metrics stay healthy.
- Latency spikes are bursty and correlate with one upstream host.

## Diagnosis
- Check the health and latency dashboards of the upstream dependency.
- Review client timeout, retry and circuit breaker settings for retry storms.
- Confirm DNS and network path to the dependency are healthy.

## Mitigation
- Inspect upstream dependency health and retry and backoff configuration.
- Enable or tighten the circuit breaker so failures stop cascading.
- Fail over to a secondary provider only with human approval.
