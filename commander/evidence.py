"""Normalize selected incident signals without retaining raw log text."""

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

MAX_FILE_BYTES = 2_000_000
MAX_SIGNALS = 200
NAME = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}$")
TRIAGE_MAP = {
    "CrashLoopBackOff": "CRASH_LOOP", "OOMKilled": "OOM_KILLED",
    "ImagePullBackOff": "IMAGE_PULL", "ErrImagePull": "IMAGE_PULL",
    "CreateContainerConfigError": "CONFIG_ERROR", "CreateContainerError": "CONFIG_ERROR",
    "Unschedulable": "UNSCHEDULABLE", "UnavailableReplicas": "UNAVAILABLE_REPLICAS",
    "ProgressDeadlineExceeded": "ROLLOUT_STALLED", "NotReady": "NOT_READY",
    "HighRestarts": "HIGH_RESTARTS", "PodFailed": "POD_FAILED",
}
ALERT_MAP = {"SLOBurnRatePage": "SLO_FAST_BURN", "SLOBurnRateTicket": "SLO_SLOW_BURN",
             "SLOTelemetryMissing": "TELEMETRY_MISSING"}
SIGNAL_SOURCES = {
    "DEPLOYMENT_CHANGE": "deployment", "MEMORY_PRESSURE": "metrics",
    "NODE_PRESSURE": "metrics", "UPSTREAM_ERRORS": "metrics",
    "DB_TIMEOUTS": "logs", "DNS_ERRORS": "logs", "CONFIG_CHANGE": "deployment",
}


@dataclass(frozen=True)
class Evidence:
    id: str
    kind: str
    source: str
    observed_at: str


def read_json(path):
    with Path(path).open("rb") as handle:
        data = handle.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("Input exceeds 2 MB limit")
    return json.loads(data)


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Expected ISO-8601 timestamp")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timestamp must include timezone")
    return parsed.astimezone(timezone.utc)


def iso(value):
    return value.isoformat().replace("+00:00", "Z")


def identifier(value, label):
    if not isinstance(value, str) or not NAME.fullmatch(value):
        raise ValueError(f"Invalid {label}")
    return value


def list_of_dicts(value, label):
    if not isinstance(value, list) or len(value) > MAX_SIGNALS or any(
        not isinstance(item, dict) for item in value
    ):
        raise ValueError(f"{label} must have up to {MAX_SIGNALS} objects")
    return value


def resource_matches(resource, service):
    if not isinstance(resource, str):
        return False
    kind, sep, name = resource.partition("/")
    name = name.split(":")[0]
    return bool(sep) and (
        (kind == "deployment" and name == service)
        or (kind == "pod" and name.startswith(service + "-"))
    )


def normalize(bundle):
    if not isinstance(bundle, dict):
        raise ValueError("Bundle must be an object")
    incident = identifier(bundle.get("incident_id"), "incident_id")
    service = identifier(bundle.get("service"), "service")
    observed = timestamp(bundle.get("observed_at"))
    rows = set()
    ignored = {"stale_signals": 0, "unmatched_findings": 0, "unmatched_alerts": 0}

    def add(kind, source, ts):
        rows.add((iso(ts), source, kind))

    for signal in list_of_dicts(bundle.get("signals", []), "signals"):
        kind = signal.get("kind")
        if not isinstance(kind, str) or kind not in SIGNAL_SOURCES:
            raise ValueError("Unknown normalized signal kind")
        ts = timestamp(signal.get("observed_at"))
        age = (observed - ts).total_seconds()
        if age < 0:
            raise ValueError("Signal timestamp is later than bundle observation")
        if age > 3600:
            ignored["stale_signals"] += 1
            continue
        add(kind, SIGNAL_SOURCES[kind], ts)

    triage = bundle.get("kube_triage", {})
    if not isinstance(triage, dict):
        raise ValueError("kube_triage must be an object")
    for finding in list_of_dicts(triage.get("findings", []), "kube_triage.findings"):
        reason = finding.get("reason")
        if (not isinstance(reason, str) or reason not in TRIAGE_MAP
                or not resource_matches(finding.get("resource"), service)):
            ignored["unmatched_findings"] += 1
            continue
        # Kube-Triage is a current snapshot; historical OOM/restart findings
        # do not establish the time of the original failure.
        add(TRIAGE_MAP[reason], "kube-triage", observed)

    prom = bundle.get("prometheus", {"status": "success", "data": {"alerts": []}})
    if not isinstance(prom, dict) or prom.get("status") != "success" or not isinstance(prom.get("data"), dict):
        raise ValueError("Expected successful Prometheus /api/v1/alerts response")
    for alert in list_of_dicts(prom["data"].get("alerts"), "prometheus.data.alerts"):
        labels = alert.get("labels")
        name = labels.get("alertname") if isinstance(labels, dict) else None
        if (not isinstance(name, str) or name not in ALERT_MAP
                or labels.get("service") != service or alert.get("state") != "firing"):
            ignored["unmatched_alerts"] += 1
            continue
        add(ALERT_MAP[name], "prometheus", observed)

    if len(rows) > MAX_SIGNALS:
        raise ValueError("Too many normalized signals")
    evidence = [Evidence(f"E{i:03d}", kind, source, ts)
                for i, (ts, source, kind) in enumerate(sorted(rows), 1)]
    return incident, service, iso(observed), evidence, ignored
