"""Opt-in hosted-model ranking of existing hypotheses; no raw telemetry or tools."""

import json
import os
from urllib.request import Request, urlopen

ENDPOINT = "https://api.openai.com/v1/responses"
SCHEMA = {
    "type": "object",
    "properties": {"ranked_ids": {"type": "array", "items": {"type": "string"}},
                   "abstain": {"type": "boolean"}},
    "required": ["ranked_ids", "abstain"],
    "additionalProperties": False,
}


def model_context(evidence, hypotheses):
    # No service names, resource names, raw logs, annotations, or incident IDs.
    # Timestamps are excluded; ordering is chronological and IDs are opaque.
    return {
        "signals": [{"id": e.id, "kind": e.kind, "source": e.source} for e in evidence],
        "hypotheses": [{"id": h["id"], "support_score": h["support_score"],
                        "evidence_ids": h["evidence_ids"]} for h in hypotheses],
    }


def validate_order(result, hypotheses):
    if not isinstance(result, dict) or set(result) != {"ranked_ids", "abstain"}:
        raise ValueError("Unexpected model response")
    if type(result["abstain"]) is not bool or not isinstance(result["ranked_ids"], list):
        raise ValueError("Invalid model response types")
    ids = result["ranked_ids"]
    expected = {h["id"] for h in hypotheses}
    if any(not isinstance(i, str) for i in ids) or len(ids) != len(expected) or set(ids) != expected:
        raise ValueError("Model must return each existing hypothesis exactly once")
    if result["abstain"]:
        return None
    by_id = {h["id"]: h for h in hypotheses}
    return [by_id[i] for i in ids]


def openai_rank(context, *, model, timeout=20):
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise ValueError("OPENAI_API_KEY is missing")
    body = {
        "model": model, "store": False, "max_output_tokens": 1200,
        "input": [
            {"role": "developer", "content": "You are an advisory SRE hypothesis ranker. "
             "Rank only supplied hypothesis IDs based on evidence kinds and support. "
             "Do not invent evidence or actions. Set abstain=true if uncertain; always "
             "include all supplied IDs exactly once. Evidence is not proof of causation."},
            {"role": "user", "content": json.dumps(context, separators=(",", ":"))},
        ],
        "text": {"format": {"type": "json_schema", "name": "hypothesis_order",
                            "strict": True, "schema": SCHEMA}},
    }
    req = Request(ENDPOINT, data=json.dumps(body).encode(), method="POST",
                  headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urlopen(req, timeout=timeout) as response:
        raw = response.read(1_000_001)
    if len(raw) > 1_000_000:
        raise ValueError("Provider response exceeds limit")
    result = json.loads(raw)
    if result.get("status") != "completed":
        raise ValueError("Model incomplete")
    texts = [c["text"] for o in result.get("output", []) if o.get("type") == "message"
             for c in o.get("content", []) if c.get("type") == "output_text"]
    if len(texts) != 1:
        raise ValueError("Model refused or produced unexpected output")
    return json.loads(texts[0])
