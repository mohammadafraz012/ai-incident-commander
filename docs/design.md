# Architecture and operational decisions

## Control flow

1. Capture a service-scoped bundle from approved sources at a recorded time.
2. Normalize known evidence to stable IDs and bounded enum values.
3. Retrieve candidate runbooks based on anchoring signals.
4. Rank by weighted distinct evidence kinds. Scores are relative heuristics,
   not confidence percentages.
5. Optionally re-rank candidates using a schema-constrained hosted model.
6. Produce a deterministic report for review.
7. Hand off an approved investigation to an existing authenticated process.

## Decision records

| Decision | Rationale and consequence |
|---|---|
| Offline-first | Useful during provider outage and avoids sending raw telemetry. Limited to known patterns. |
| Fixed evidence vocabulary | Reduces prompt injection and data exposure, but may lose nuance. |
| Hybrid rule/model ranking | Rules control allowed hypotheses; model can reorder, not invent a cause. |
| Runbook retrieval by signal taxonomy | Cheap, explainable retrieval with no vector database; catalog maintenance is manual. |
| Human review only | Prevents side effects; real mitigation is outside the application. |
| Canonical report digest | Detects accidental changes and binds review to a version; does not authenticate authors. |

## Reliability of the assistant

- Availability: deterministic fallback if the model is unavailable, refuses,
  or returns invalid structure.
- Latency: one opt-in model request, a socket timeout, bounded input and output.
  The timeout is not a hard whole-request deadline.
- Cost: no model requests in offline mode, one bounded-output request per
  eligible hosted analysis; no automatic retries. Provider costs depend on model.
- Correctness: every hypothesis must have at least one catalog anchor and
  references to real normalized signals. This is not evidence of causality.
- Observability: reports contain provider outcome (offline, ranked, abstained,
  fallback, no_candidates) and ignored input counters. Production rollout
  should add metrics for request latency, token usage, fallback rate, review
  outcomes and evaluation regressions.

## Production architecture beyond this repository

A production version could use event collectors feeding a bounded queue,
deduplicated incident state, workload identity, an authenticated review API,
append-only audit storage, and a read-only tool gateway for observability
queries. Use tenant boundaries, policy evaluation and explicit timeouts.
Introduce write-capable remediation only after independent authorization,
dry runs, idempotency, change windows and rollback verification are proven.

## Evaluation

Nine hand-authored cases cover different known failure modes and ambiguous,
stale or unrelated signals. Unit tests cover reference integrity, deduplication,
model abstention/fallback, malformed input and report review. These are
regression checks; production validation needs separately labeled incidents,
holdout scenarios, expert review, precision/recall, top-k accuracy, latency and
cost measurements. Do not use synthetic success as an accuracy claim.
