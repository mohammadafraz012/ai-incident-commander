# Input contract

The CLI consumes local JSON snapshots, not live infrastructure credentials.
Use a fresh capture for a single service and a consistent UTC observation time.

## Kube-Triage

Run read-only collection against an authorized test context and namespace:

```bash
python3 -m kubetriage --context my-test-cluster --namespace staging --format json > triage.json
```

Execute the command from the Kube-Triage project. Use the resulting
`findings` array with `resource` and `reason` fields. Only known reasons and
matching deployment names or pod prefixes are retained. A pod prefix is a
heuristic; production collectors should resolve owner references and service
ownership. Kube-Triage findings have no original event time; the report
records snapshot observation time, not original failure time.

## SLO Control Plane

From an authorized Prometheus instance, export its /api/v1/alerts JSON
response. Use approved authentication and TLS; for the local Compose demo:

```bash
curl --fail --silent --show-error http://127.0.0.1:9090/api/v1/alerts > alerts.json
```

The adapter accepts a successful response containing `data.alerts`. It keeps
firing SLOBurnRatePage, SLOBurnRateTicket, and SLOTelemetryMissing alerts only
when their service label matches. Alert annotations and free text are not
forwarded; activeAt is not retained. Telemetry-missing indicates an observation
gap, not customer-facing failure.

## Normalized operational signals

Supply a JSON array of objects with a known `kind` and timezone-aware
`observed_at`. These summarize already-reviewed evidence from your
deployment, metrics and log tools:

- DEPLOYMENT_CHANGE, CONFIG_CHANGE
- MEMORY_PRESSURE, NODE_PRESSURE, UPSTREAM_ERRORS
- DB_TIMEOUTS, DNS_ERRORS

These are observations, not raw log ingestion. Signals must be for the target
service; the 60-minute lookback is fixed for this version. No raw payloads,
queries or messages are needed.

## Failure behavior

Invalid timestamps, unknown normalized signal kinds, malformed JSON,
oversized input and failed Prometheus captures are input errors. Unknown
Kube-Triage reasons or unrelated findings are counted but not interpreted.
Duplicate normalized observations collapse by kind/source/time, and rank
support counts each kind once. Capture gaps may still yield incomplete or
misleading reports; confirm against the original telemetry.
