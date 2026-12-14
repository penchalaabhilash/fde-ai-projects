# DB connection pool exhaustion

## Symptoms
- Logs show "connection timeout waiting for db pool" and "connection pool exhausted, request refused".
- The db_connections metric sits at 90 percent or more of the configured pool size.
- Request latency climbs several times above baseline while CPU stays normal.

## Diagnosis
- Compare active connections against the configured pool maximum.
- Look for slow queries or long transactions holding connections open.
- Check for a recent deploy that changed pool size, query patterns or traffic routing.
- Check for a connection leak: connections that are acquired and never released.

## Mitigation
- Validate connection pool saturation before changing anything.
- If a leak or runaway query is confirmed, restart the affected deployment during a safe window.
- Increase pool size only if the database has headroom for more connections.
