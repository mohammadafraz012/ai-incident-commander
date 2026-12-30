"""Human-readable incident brief for local operational review."""

from .engine import digest


def markdown(report):
    body = {k: v for k, v in report.items() if k != "report_id"}
    if digest(body) != report.get("report_id"):
        raise ValueError("Report digest mismatch")
    lines = [
        f"# Incident {report['incident_id']}",
        "",
        f"- **Service:** {report['service']}",
        f"- **Observed at:** {report['observed_at']}",
        f"- **Decision:** {report['decision']}",
        f"- **AI mode:** {report['ai']['status']}",
        "",
        "## Evidence timeline",
        "",
        "| ID | Observation time (UTC) | Source | Signal |",
        "|---|---|---|---|",
    ]
    for e in report["evidence"]:
        lines.append(f"| {e['id']} | {e['observed_at']} | {e['source']} | {e['kind']} |")
    lines += ["", "## Ranked hypotheses", "",
              "Scores represent heuristic support, not probabilities or proof of causation.", ""]
    if not report["hypotheses"]:
        lines += ["Insufficient specific evidence. Continue manual investigation.", ""]
    for i, h in enumerate(report["hypotheses"], 1):
        lines += [f"### {i}. {h['title']}", "",
                  f"- Support score: {h['support_score']}",
                  f"- Evidence: {', '.join(h['evidence_ids'])}",
                  f"- Review action: `{h['action_id']}`", "",
                  "**Investigation steps**", ""]
        lines += [f"- {step}" for step in h["investigation_steps"]]
        lines += ["", f"**Recovery verification:** {h['verification']}", ""]
    lines += ["## Human review", "",
              "No remediation executed. Validate findings and use approved operational procedures.",
              "", f"Report ID: `{report['report_id']}`", ""]
    return "\n".join(lines)
