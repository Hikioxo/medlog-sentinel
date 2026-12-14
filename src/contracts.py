"""Versioned report fields shared by the analyzer, CLI and renderers."""
from typing import Literal, NotRequired, TypedDict

SCHEMA_VERSION: Literal[1] = 1
Status = Literal["ok", "partial", "empty", "invalid"]


class Parsing(TypedDict):
    valid: int
    blank: int
    malformed: int
    unsupported: int
    encoding_errors: int
    oversized: int
    rejected: int
    skipped: int
    total: int


class Observations(TypedDict):
    error_or_critical_records: int
    anomaly_records: int
    anomaly_span_seconds: int | None


class Finding(TypedDict):
    service: str
    area: str
    threshold_ms: int
    anomalies: int
    errors: int
    breaches: int
    timeout_markers: int
    checks: list[str]


class RCA(TypedDict):
    triage: list[Finding]
    observed: Observations | None
    suspected_causes: list[str]
    root_cause: str | None


class TimeRange(TypedDict):
    start: str
    end: str


class Latency(TypedDict):
    average_ms: float
    max_ms: int
    max_service: str
    threshold_breaches: int
    breach_percent: float


class Event(TypedDict):
    time: str
    level: str
    service: str
    message: str
    latency_ms: int


class Diagnostics(TypedDict):
    service_thresholds_ms: dict[str, int]
    schema_version: Literal[1]
    status: Status
    total_logs: int
    details_omitted: int
    threshold_ms: int
    incident_duration_seconds: int | None
    rca: RCA
    parsing: NotRequired[Parsing]
    time_range: NotRequired[TimeRange]
    level_distribution: NotRequired[dict[str, int]]
    failing_services: NotRequired[dict[str, int]]
    latency_metrics: NotRequired[Latency]
    critical_events: NotRequired[list[Event]]
