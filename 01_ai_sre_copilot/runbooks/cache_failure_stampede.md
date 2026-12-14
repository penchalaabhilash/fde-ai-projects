# Cache failure and stampede

## Symptoms
- Cache hit ratio drops sharply and the database or origin load rises at the same moment.
- Logs show cache miss storms, redis connection refused errors or eviction warnings.
- Latency rises across many endpoints that share the cache.

## Diagnosis
- Check the cache cluster health, memory use and eviction rate.
- Look for a mass expiry caused by identical TTLs set at the same time.
- Confirm clients are reconnecting correctly after a cache restart.

## Mitigation
- Clear cache only for the affected key space, not the whole cluster.
- Warm the cache gradually and add jitter to TTLs to prevent a repeat stampede.
- Scale the origin temporarily if the miss storm is overloading it.
