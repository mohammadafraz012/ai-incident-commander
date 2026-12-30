"""Trusted investigation catalog. No arbitrary actions are accepted from a model."""

CATALOG = {
    "memory": {
        "title": "Container memory pressure",
        "anchors": {"OOM_KILLED", "MEMORY_PRESSURE"},
        "weights": {"OOM_KILLED": 4, "MEMORY_PRESSURE": 3, "CRASH_LOOP": 1,
                    "HIGH_RESTARTS": 1, "UNAVAILABLE_REPLICAS": 1},
        "action": "investigate-memory",
        "steps": ["Compare container memory utilization with requests and limits.",
                  "Inspect prior termination reasons and recent runtime changes.",
                  "Confirm whether memory is the primary cause; assess an approved mitigation."],
        "verification": "Check restart rate, ready replicas and user-visible SLI after mitigation.",
    },
    "rollout": {
        "title": "Deployment or configuration regression",
        "anchors": {"DEPLOYMENT_CHANGE", "CONFIG_CHANGE", "ROLLOUT_STALLED", "CONFIG_ERROR"},
        "weights": {"DEPLOYMENT_CHANGE": 3, "CONFIG_CHANGE": 3, "ROLLOUT_STALLED": 4,
                    "CONFIG_ERROR": 4, "CRASH_LOOP": 1, "UNAVAILABLE_REPLICAS": 1, "NOT_READY": 1},
        "action": "investigate-rollout",
        "steps": ["Compare the change timeline with first observed service degradation.",
                  "Inspect rollout status, image revisions and configuration references.",
                  "Assess the approved rollback runbook only if causality is supported."],
        "verification": "Confirm desired replicas available and both SLO burn windows recovering.",
    },
    "dependency": {
        "title": "Downstream dependency or network degradation",
        "anchors": {"DB_TIMEOUTS", "UPSTREAM_ERRORS", "DNS_ERRORS"},
        "weights": {"DB_TIMEOUTS": 4, "UPSTREAM_ERRORS": 3, "DNS_ERRORS": 3, "NOT_READY": 1},
        "action": "investigate-dependency",
        "steps": ["Inspect dependency latency, error ratios and connection saturation.",
                  "Check DNS resolution and network policy from an authorized test workload.",
                  "Confirm the dependency failure before coordinating mitigation."],
        "verification": "Check downstream latency, error rates and client-facing availability.",
    },
    "capacity": {
        "title": "Scheduling or node capacity pressure",
        "anchors": {"UNSCHEDULABLE", "NODE_PRESSURE"},
        "weights": {"UNSCHEDULABLE": 4, "NODE_PRESSURE": 3, "UNAVAILABLE_REPLICAS": 1},
        "action": "investigate-capacity",
        "steps": ["Inspect scheduling events, node allocatable resources and pending claims.",
                  "Review taints, affinity, quotas and autoscaler signals.",
                  "Confirm available capacity before requesting an approved scaling change."],
        "verification": "Check pending pods, node pressure and deployment availability.",
    },
    "registry": {
        "title": "Container image or registry access failure",
        "anchors": {"IMAGE_PULL"},
        "weights": {"IMAGE_PULL": 4, "UNAVAILABLE_REPLICAS": 1},
        "action": "investigate-registry",
        "steps": ["Verify image tag/digest and registry health.",
                  "Check authorized workload identity and image pull configuration.",
                  "Confirm registry failure before replacing the image reference."],
        "verification": "Check successful image pulls and ready replicas.",
    },
}
ACTIONS = {v["action"] for v in CATALOG.values()}
IMPACT = {"SLO_FAST_BURN", "SLO_SLOW_BURN", "TELEMETRY_MISSING"}


def rank(evidence):
    # Distinct signal kinds count once, preventing repeated alerts dominating.
    kinds = {e.kind for e in evidence}
    hypotheses = []
    for key, runbook in CATALOG.items():
        if not runbook["anchors"] & kinds:
            continue
        support = kinds & runbook["weights"].keys()
        score = sum(runbook["weights"][kind] for kind in support)
        refs = [e.id for e in evidence if e.kind in support]
        hypotheses.append({"id": key, "title": runbook["title"], "support_score": score,
                           "evidence_ids": refs, "action_id": runbook["action"],
                           "investigation_steps": runbook["steps"],
                           "verification": runbook["verification"]})
    return sorted(hypotheses, key=lambda h: (-h["support_score"], h["id"]))
