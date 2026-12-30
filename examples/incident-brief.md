# Incident inc-demo-001

- **Service:** checkout
- **Observed at:** 2026-01-01T10:15:00Z
- **Decision:** human_review_required
- **AI mode:** offline

## Evidence timeline

| ID | Observation time (UTC) | Source | Signal |
|---|---|---|---|
| E001 | 2026-01-01T10:05:00Z | deployment | DEPLOYMENT_CHANGE |
| E002 | 2026-01-01T10:13:00Z | metrics | MEMORY_PRESSURE |
| E003 | 2026-01-01T10:15:00Z | kube-triage | CRASH_LOOP |
| E004 | 2026-01-01T10:15:00Z | kube-triage | OOM_KILLED |
| E005 | 2026-01-01T10:15:00Z | kube-triage | UNAVAILABLE_REPLICAS |
| E006 | 2026-01-01T10:15:00Z | prometheus | SLO_FAST_BURN |

## Ranked hypotheses

Scores represent heuristic support, not probabilities or proof of causation.

### 1. Container memory pressure

- Support score: 9
- Evidence: E002, E003, E004, E005
- Review action: `investigate-memory`

**Investigation steps**

- Compare container memory utilization with requests and limits.
- Inspect prior termination reasons and recent runtime changes.
- Confirm whether memory is the primary cause; assess an approved mitigation.

**Recovery verification:** Check restart rate, ready replicas and user-visible SLI after mitigation.

### 2. Deployment or configuration regression

- Support score: 5
- Evidence: E001, E003, E005
- Review action: `investigate-rollout`

**Investigation steps**

- Compare the change timeline with first observed service degradation.
- Inspect rollout status, image revisions and configuration references.
- Assess the approved rollback runbook only if causality is supported.

**Recovery verification:** Confirm desired replicas available and both SLO burn windows recovering.

## Human review

No remediation executed. Validate findings and use approved operational procedures.

Report ID: `1ac7334a523fbad21592ef045b2a2c490b1a45ae92735a6032df1dd9576ff657`
