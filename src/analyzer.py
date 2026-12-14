from collections import Counter
from datetime import datetime
from heapq import heappush, heappushpop
from typing import Iterable
from .contracts import Diagnostics, Finding, SCHEMA_VERSION
from .parser import LogEntry
from .redaction import redact_entries, SERVICE_AREAS

MAX_DETAILS = 1000
CHECKS = {
    "SIMRS/HIS": "Compare application request latency with dependency timings in this window.",
    "LIS": "Compare order and result queue depths with interface acknowledgements.",
    "pharmacy": "Check dispensing queue age and inventory interface acknowledgements.",
    "billing": "Review charge submission counts and downstream rejection codes.",
    "integration": "Compare gateway response codes with upstream availability.",
    "database": "Compare connection wait times, active connections and query latency.",
    "unknown": "Identify the service locally and compare its error and latency trends.",
}


class LogAnalyzer:
    def __init__(self, entries: Iterable[LogEntry], latency_threshold_ms: int = 1500,
                 service_thresholds: dict[str, int] | None = None):
        self.thresholds = dict(service_thresholds or {})
        if any(s not in SERVICE_AREAS or type(t) is not int or t < 0 for s, t in self.thresholds.items()):
            raise ValueError("Invalid service threshold")
        safe = redact_entries(entries)
        self.entries = list(safe) if isinstance(entries, list) else safe
        self.latency_threshold_ms = latency_threshold_ms

    def run_diagnostics(self) -> Diagnostics:
        total_logs = latency_sum = breaches = anomaly_count = 0
        level_counts = Counter()
        service_errors = Counter()
        findings: dict[str, Finding] = {}
        start = first_anomaly = datetime.max
        end = last_anomaly = datetime.min
        peak = None
        details = []
        for entry in self.entries:
            total_logs += 1
            stamp = entry.timestamp
            start, end = min(start, stamp), max(end, stamp)
            level_counts[entry.level] += 1
            latency_sum += entry.latency_ms
            if (peak is None or entry.latency_ms > peak.latency_ms or
                    (entry.latency_ms == peak.latency_ms and stamp < peak.timestamp)):
                peak = entry
            error = entry.level in ("ERROR", "CRITICAL")
            if error:
                service_errors[entry.service] += 1
            threshold = self.thresholds.get(entry.service, self.latency_threshold_ms)
            slow = entry.latency_ms >= threshold
            breaches += int(slow)
            if error or slow:
                if entry.service not in findings:
                    area = SERVICE_AREAS.get(entry.service, "unknown")
                    findings[entry.service] = {
                        "service": entry.service, "area": area, "threshold_ms": threshold,
                        "anomalies": 0, "errors": 0, "breaches": 0, "timeout_markers": 0,
                        "checks": [CHECKS[area]],
                    }
                finding = findings[entry.service]
                finding["anomalies"] += 1
                finding["errors"] += int(error)
                finding["breaches"] += int(slow)
                if entry.timeout_marker:
                    if not finding["timeout_markers"]:
                        finding["checks"].append("Compare client timeout settings with upstream response times.")
                    finding["timeout_markers"] += 1
                anomaly_count += 1
                first_anomaly = min(first_anomaly, stamp)
                last_anomaly = max(last_anomaly, stamp)
                # Keep the earliest records, breaking time ties by input order.
                item = (datetime.max - stamp, -total_logs, entry)
                if len(details) < MAX_DETAILS:
                    heappush(details, item)
                else:
                    heappushpop(details, item)

        summary: Diagnostics = {
            "schema_version": SCHEMA_VERSION,
            "status": "partial" if anomaly_count > len(details) else "ok",
            "total_logs": total_logs,
            "details_omitted": anomaly_count - len(details),
            "threshold_ms": self.latency_threshold_ms,
            "service_thresholds_ms": self.thresholds.copy(),
            "incident_duration_seconds": None,
            "rca": {"observed": None, "suspected_causes": [], "root_cause": None,
                    "triage": list(findings.values())},
        }
        if peak is None:
            return {**summary, "status": "empty"}

        # Log timestamps bound observations, not incident onset or recovery.
        summary["rca"]["observed"] = {
            "error_or_critical_records": sum(service_errors.values()),
            "anomaly_records": anomaly_count,
            "anomaly_span_seconds": (
                int((last_anomaly - first_anomaly).total_seconds())
                if anomaly_count else None
            ),
        }
        
        avg_latency = latency_sum / total_logs

        return {
            **summary,
            "time_range": {
                "start": start.isoformat(),
                "end": end.isoformat(),
            },
            "level_distribution": dict(level_counts),
            "failing_services": dict(service_errors.most_common()),
            "latency_metrics": {
                "average_ms": round(avg_latency, 2),
                "max_ms": peak.latency_ms,
                "max_service": peak.service,
                "threshold_breaches": breaches,
                "breach_percent": round(100 * breaches / total_logs, 2),
            },
            "critical_events": [
                {
                    "time": e.timestamp.isoformat(),
                    "level": e.level,
                    "service": e.service,
                    "message": e.message,
                    "latency_ms": e.latency_ms,
                }
                for _, _, e in sorted(details, reverse=True)
            ],
        }
