import json
from .contracts import Diagnostics

class IncidentReporter:
    @staticmethod
    def to_markdown(diagnostics: Diagnostics) -> str:
        parsing = [
            f"**Schema version:** {diagnostics['schema_version']}",
            f"**Report status:** {diagnostics['status']}",
        ]
        if "threshold_ms" in diagnostics:
            parsing.append(f"**Default latency threshold:** >= {diagnostics['threshold_ms']} ms")
        for service, threshold in diagnostics["service_thresholds_ms"].items():
            parsing.append(f"- `{service}` threshold: >= {threshold} ms")
        if "parsing" in diagnostics:
            counts = diagnostics["parsing"]
            parsing.extend([
                ", ".join(f"{key}: {value}" for key, value in counts.items()),
                "",
            ])
        conclusions = [
            "Incident duration: unknown",
            "Suspected causes: none inferred",
            "Root cause: unknown",
        ]
        if diagnostics.get("total_logs", 0) == 0:
            return "\n".join(["# Incident Report", *parsing, "No valid log entries found to analyze.", *conclusions])

        metrics = diagnostics["latency_metrics"]
        levels = diagnostics["level_distribution"]
        failing = diagnostics["failing_services"]
        observed = diagnostics["rca"]["observed"]
        assert observed is not None
        span = observed["anomaly_span_seconds"]

        lines = [
            "# Automated System Diagnostic & RCA Summary",
            *parsing,
            f"**Analysis Window:** `{diagnostics['time_range']['start']}` to `{diagnostics['time_range']['end']}`",
            f"**Total Events Processed:** {diagnostics['total_logs']}",
            "",
            "## 1. Severity Breakdown",
        ]

        for level, count in levels.items():
            lines.append(f"- **{level}:** {count} events")

        lines.extend([
            "",
            "## 2. Latency & Performance Metrics",
            f"- **Average Response Time:** {metrics['average_ms']} ms",
            f"- **Peak Latency:** {metrics['max_ms']} ms (Module: `{metrics['max_service']}`)",
            f"- **Latency Threshold Breaches:** {metrics['threshold_breaches']} events",
            f"- **Breaches among valid records:** {metrics['breach_percent']}%",
            "",
            "## 3. Impacted Subsystems (Error Hotspots)",
        ])

        if failing:
            for srv, err_count in failing.items():
                lines.append(f"- `{srv}`: {err_count} ERROR or CRITICAL record(s)")
        else:
            lines.append("- No ERROR or CRITICAL records observed.")

        lines.extend([
            "",
            "## 4. Anomaly Timeline (Errors & High Latency)",
            f"Details omitted: {diagnostics['details_omitted']}",
            "",
            "| Time | Level | Module | Latency | Event Details |",
            "|------|-------|--------|---------|---------------|",
        ])

        for ev in diagnostics["critical_events"]:
            lines.append(
                f"| {ev['time']} | **{ev['level']}** | `{ev['service']}` | {ev['latency_ms']}ms | {ev['message']} |"
            )

        lines.extend([
            "",
            "## 5. RCA",
            f"- Observed ERROR or CRITICAL records: {observed['error_or_critical_records']}",
            f"- Observed anomaly records: {observed['anomaly_records']}",
            f"- Observed anomaly span (seconds): {span if span is not None else 'unavailable'}",
            *(f"- {item}" for item in conclusions),
        ])
        for item in diagnostics["rca"]["triage"]:
            lines.extend([
                "",
                f"### {item['area']} (`{item['service']}`)",
                f"- Anomalies: {item['anomalies']}, ERROR or CRITICAL: {item['errors']}, "
                f"breaches at >= {item['threshold_ms']} ms: {item['breaches']}, "
                f"timeout markers: {item['timeout_markers']}",
            ])
            lines.extend(f"- Suggested check: {check}" for check in item["checks"])
        return "\n".join(lines)

    @staticmethod
    def to_json(diagnostics: Diagnostics) -> str:
        return json.dumps(diagnostics, indent=2)
