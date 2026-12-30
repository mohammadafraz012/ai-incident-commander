# Threat model

## Assets and trust boundaries

- Raw telemetry may include tenant information, identifiers, secrets or
  malicious instructions. It enters only a local file parsing boundary.
- Only predefined signal kinds, sources, candidate IDs and local reference
  IDs are allowed into the optional hosted model context.
- The rule catalog, executable code and CLI are trusted software. Treat
  input files and provider outputs as untrusted.
- Review artifacts are local JSON records, not authorization credentials.

## Controls

| Threat | Control | Residual risk |
|---|---|---|
| Prompt injection in raw logs or alert annotations | Discard free text; enum-only context | An attacker can forge plausible telemetry; verify source integrity. |
| Model invents resources, commands or actions | Validate exact candidate permutation; no execution API | Plausible but incorrect ordering remains possible. |
| Sensitive data disclosure | Offline default; fixed endpoint and minimized context | Signal patterns can still be sensitive; organizational approval required. |
| Accidental report mutation | SHA-256 report digest and no-overwrite writes | Attacker can recompute a digest; no cryptographic authentication. |
| Untrusted reviewer | Explicit review record, no side effects | Reviewer name is self-asserted. Use enterprise identity and signed approval. |
| Provider outage/refusal | Deterministic fallback, bounded response and timeout | Offline catalog may not cover novel incidents. |
| Excessive input | Max 2 MB JSON file, 200 entries per source and 200 normalized signals | No multi-tenant isolation; local resource controls recommended. |

Do not use production secrets, raw logs or customer data in public examples.
Never grant an LLM unrestricted shell, cloud or Kubernetes access. Review
and independently validate any mitigation, then follow existing change and
incident procedures. The demo has no write-capable tool interface.
