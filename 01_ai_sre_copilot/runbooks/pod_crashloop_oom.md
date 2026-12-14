# Pod crash loop from out-of-memory kills

## Symptoms
- Pods restart repeatedly with reason OOMKilled, and kubectl shows CrashLoopBackOff.
- Logs end abruptly with no shutdown message, or show "out of memory" and "heap" errors.
- Memory metric climbs steadily until the container limit, then drops after the restart.

## Diagnosis
- Check container memory requests and limits against the observed working set.
- Look for a memory leak after a recent release by comparing memory growth per version.
- Check for unbounded caches, large payloads or a traffic surge.

## Mitigation
- Restart pod to restore service while the leak is investigated.
- Raise the memory limit as a temporary measure with approval.
- Roll back the release if memory growth started with a specific deploy.
