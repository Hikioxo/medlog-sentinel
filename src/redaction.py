"""Project parsed records onto the fields allowed in diagnostics."""
from dataclasses import replace
from typing import Iterable, Iterator

from .parser import LogEntry


SERVICE_AREAS = {
    "AUTH-SVC": "SIMRS/HIS", "EMR-API": "SIMRS/HIS", "SIMRS": "SIMRS/HIS",
    "HIS": "SIMRS/HIS", "LAB-LIS": "LIS", "LIS": "LIS",
    "PHARMACY": "pharmacy", "BILLING": "billing",
    "GATEWAY": "integration", "INTEGRATION": "integration", "DB-POOL": "database",
}
KNOWN_SERVICES = frozenset(SERVICE_AREAS)
KNOWN_LEVELS = {"TRACE", "DEBUG", "INFO", "WARN", "WARNING", "ERROR", "CRITICAL", "FATAL"}


def redact_entries(entries: Iterable[LogEntry]) -> Iterator[LogEntry]:
    aliases = {}
    for entry in entries:
        service = entry.service
        if service not in KNOWN_SERVICES:
            service = aliases.setdefault(service, f"service-{len(aliases) + 1}")
        yield replace(
            entry,
            service=service,
            level=entry.level if entry.level in KNOWN_LEVELS else "OTHER",
            message="[REDACTED]",
            timeout_marker=entry.message.partition(" ")[0] == "TIMEOUT",
            raw_line="",
        )
