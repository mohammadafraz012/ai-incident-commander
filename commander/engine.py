"""Build incident reports and human review artifacts without executing actions."""

import hashlib
import json
from dataclasses import asdict
from datetime import datetime, timezone
from urllib.error import URLError

from .evidence import normalize, identifier, iso
from .runbooks import rank, IMPACT, ACTIONS
from .llm import model_context, validate_order, openai_rank


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def analyze(bundle, *, provider="offline", model=None, backend=openai_rank):
    incident, service, observed_at, evidence, ignored = normalize(bundle)
    hypotheses = rank(evidence)
    ai = {"provider": provider, "status": "offline", "model": None}
    if provider == "openai":
        if not model:
            raise ValueError("--model must be specified with --provider openai")
        ai["model"] = model
        if not hypotheses:
            ai["status"] = "no_candidates"
        else:
            try:
                result = backend(model_context(evidence, hypotheses), model=model)
                ranked = validate_order(result, hypotheses)
                if ranked is None:
                    ai["status"] = "abstained"
                else:
                    hypotheses = ranked
                    ai["status"] = "ranked"
            except (OSError, URLError, ValueError, TypeError, KeyError, AttributeError):
                # Never print provider payloads or keys. Fall back to offline rank.
                ai["status"] = "fallback"
    elif provider != "offline":
        raise ValueError("Unsupported provider")

    body = {"schema_version": 1, "incident_id": incident, "service": service,
            "observed_at": observed_at, "evidence": [asdict(e) for e in evidence],
            "impact_evidence_ids": [e.id for e in evidence if e.kind in IMPACT],
            "hypotheses": hypotheses, "ignored": ignored, "ai": ai,
            "decision": "human_review_required" if hypotheses else "insufficient_evidence"}
    return {**body, "report_id": digest(body)}


def review(report, *, report_id, action, reviewer, decision):
    if not isinstance(report, dict):
        raise ValueError("Invalid report")
    body = {k: v for k, v in report.items() if k != "report_id"}
    if report.get("report_id") != report_id or digest(body) != report_id:
        raise ValueError("Report digest mismatch")
    if action not in ACTIONS or action not in {h["action_id"] for h in report.get("hypotheses", [])}:
        raise ValueError("Action is not a proposed catalog action")
    if decision not in {"approve", "reject"}:
        raise ValueError("Invalid review decision")
    return {"schema_version": 1, "report_id": report_id, "action_id": action,
            "reviewer": identifier(reviewer, "reviewer"), "decision": decision,
            "reviewed_at": iso(datetime.now(timezone.utc)), "execution": "not_performed"}
