# AI Incident Commander

[![Incident reasoning CI](https://github.com/mohammadafraz012/ai-incident-commander/actions/workflows/ci.yml/badge.svg)](https://github.com/mohammadafraz012/ai-incident-commander/actions/workflows/ci.yml)

**Evidence-constrained incident analysis for SRE teams.** Correlate Kubernetes
failure signals, availability alerts and normalized operational observations;
retrieve relevant investigation runbooks; optionally use a language model to
rank supported hypotheses. Keep the incident commander in control.

An LLM describing an incident convincingly is not the same as identifying its
root cause. This reference implementation separates evidence collection, rule
evaluation, model-assisted ranking and human review. All normal operations
run offline. It never executes infrastructure commands.

## Architecture

```mermaid
flowchart LR
    K[Kube-Triage JSON] --> N[Evidence normalization]
    P[Prometheus alerts JSON] --> N
    O[Normalized operational signals] --> N
    N --> R[Deterministic ranker]
    C[Trusted runbook catalog] --> R
    R --> L{Optional LLM ranking}
    L -->|Validated ordering| A[Incident report]
    L -->|Offline / abstain / error| A
    A --> H[Human review artifact]
    H --> X[External approved procedure]
```

The last step is outside the software. The model cannot create commands,
new hypothesis IDs or actions. There is no executable remediation path.

## Quick start

Python 3.11+; no third-party dependencies or credentials for offline mode.

```bash
git clone https://github.com/mohammadafraz012/ai-incident-commander.git
cd ai-incident-commander
python3 -m commander analyze --bundle examples/checkout-incident.json --output report.json
python3 -m commander render --report report.json
python3 -m commander evaluate
python3 -m unittest discover -s tests -v
```

[Read the generated incident brief](examples/incident-brief.md).

The sample checkout incident includes a recent deployment, memory pressure,
a crash loop, previous OOM evidence and a firing availability burn-rate
alert. The deterministic ranker returns memory pressure first and rollout
regression second. A recent deployment by itself does not establish causation.

## Evidence sources and existing projects

| Source | Integration |
|---|---|
| [Kube-Triage](https://github.com/mohammadafraz012/kube-triage) | Native JSON findings; known Kubernetes failure reasons |
| [SLO Control Plane](https://github.com/mohammadafraz012/slo-control-plane) | Prometheus firing alerts for fast/slow burn and missing telemetry |
| Operational observations | Explicit normalized signals from metrics, log investigation or deployment records |

Assemble local exports without any live cluster connection:

```bash
python3 -m commander assemble \
  --incident-id inc-local-001 --service checkout \
  --observed-at 2026-01-01T10:15:00Z \
  --triage triage.json --prometheus alerts.json \
  --signals signals.json --output bundle.json
python3 -m commander analyze --bundle bundle.json --output report.json
```

Use the actual collection timestamp, service and authorized capture files.
See [input contract and integration](docs/integration.md). The service scope
is a naming heuristic for the Kube-Triage adapter; validate it against real
workload ownership before production use.

## Optional AI ranking

Offline ranking does not invoke a model. To deliberately opt into hosted
model ranking, set OPENAI_API_KEY securely in your shell environment and use
a model that supports Structured Outputs:

```bash
python3 -m commander analyze --bundle examples/checkout-incident.json \
  --provider openai --model YOUR_SUPPORTED_MODEL --output ai-report.json
```

This sends only normalized signal enums, opaque evidence IDs, candidate
IDs and heuristic scores. Service names, resource names, timestamps, raw
logs, annotations and incident IDs are excluded from the request. The
OpenAI Responses API request uses a strict JSON schema, a bounded output,
a network timeout, no tools and store=false. This is not a promise of
zero provider retention; use only approved telemetry and providers.

The model's output is checked as an exact permutation of known
hypotheses. Invalid output, abstention or request failure falls back to
the deterministic ranking. No model text enters the action catalog.
See [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
for provider details. Live hosted inference is optional and is not tested
by CI; the API contract is tested with a mocked response.

## Human review

Each report contains a canonical SHA-256 report ID. A reviewer can record
an approval or rejection tied to that report and a proposed investigation
action:

```bash
REPORT_ID=$(python3 -c 'import json; print(json.load(open("report.json"))["report_id"])')
python3 -m commander review --report report.json --report-id "$REPORT_ID" \
  --action investigate-memory --reviewer oncall --decision approve --output review.json
```

This creates a review record only; it does not approve cloud access,
execute commands or change workload state. The hash detects accidental
report modification, not malicious rewriting or identity spoofing. In an
enterprise deployment, use authenticated approvals, signed artifacts and
durable audit storage.

## Evaluation and operational safeguards

- Evidence IDs are generated locally; unknown/other-service findings are excluded.
- Duplicate signals do not multiply support scores; stale manual observations
  are ignored and future observations are rejected.
- An SLO alert establishes impact, not underlying cause.
- No anchor evidence means insufficient evidence, not a guessed diagnosis.
- Model output is untrusted and cannot create new action IDs.
- Reports and review output files refuse overwrite.
- CI checks offline analysis, the hosted provider adapter with mocks,
  malicious/invalid model outputs, and nine labeled synthetic scenarios.

## Engineering documentation

- [System design and trade-offs](docs/design.md)
- [Integration contract](docs/integration.md)
- [Threat model and review policy](docs/security.md)

This is an educational, production-oriented reference implementation.
There is no live Kubernetes or Prometheus integration test, calibrated
accuracy benchmark, automatic remediation, authenticated approval service
or measured MTTR improvement. The evaluation cases are synthetic and authored
for the rule catalog; treat them as regression tests, not independent AI
accuracy evidence.
