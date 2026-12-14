import re
from dataclasses import dataclass
from datetime import datetime
from typing import Iterator, List, Optional
from .contracts import Parsing, Status

MAX_LINE_CHARS = 65536

@dataclass
class ParseStats:
    valid: int = 0
    blank: int = 0
    malformed: int = 0
    unsupported: int = 0
    encoding_errors: int = 0
    oversized: int = 0

    def summary(self) -> Parsing:
        rejected = self.malformed + self.unsupported + self.encoding_errors + self.oversized
        return {
            "valid": self.valid,
            "blank": self.blank,
            "malformed": self.malformed,
            "unsupported": self.unsupported,
            "encoding_errors": self.encoding_errors,
            "oversized": self.oversized,
            "rejected": rejected,
            "skipped": rejected + self.blank,
            "total": self.valid + rejected + self.blank,
        }

    @property
    def status(self) -> Status:
        if self.summary()["rejected"]:
            return "partial" if self.valid else "invalid"
        return "ok" if self.valid else "empty"

@dataclass
class LogEntry:
    timestamp: datetime
    level: str
    service: str
    message: str
    latency_ms: int
    raw_line: str
    timeout_marker: bool = False

class LogParser:
    # Pola: 2026-11-10 08:01:12 [INFO] [AUTH-SVC] Message [120ms]
    LOG_PATTERN = re.compile(
        r"^(?P<timestamp>\d{4}-\d{2}-\d{2}\s\d{2}:\d{2}:\d{2})\s"
        r"\[(?P<level>[A-Z]+)\]\s"
        r"\[(?P<service>[A-Z0-9-]+)\]\s"
        r"(?P<message>.*?)\s"
        r"\[(?P<latency>\d+)ms\]$"
    )

    @classmethod
    def parse_line(cls, line: str, stats: Optional[ParseStats] = None) -> Optional[LogEntry]:
        if stats is None:
            stats = ParseStats()
        if re.search(r"[\udc80-\udcff]", line):
            stats.encoding_errors += 1
            return None
        line = line.strip()
        if not line:
            stats.blank += 1
            return None
        match = cls.LOG_PATTERN.match(line)
        if not match:
            if re.match(r"\d{4}-\d{2}-\d{2}", line):
                stats.malformed += 1
            else:
                stats.unsupported += 1
            return None
        
        data = match.groupdict()
        try:
            timestamp = datetime.strptime(data["timestamp"], "%Y-%m-%d %H:%M:%S")
            latency = int(data["latency"])
            # The analyzer computes a floating-point average.
            float(latency)
        except (ValueError, OverflowError):
            stats.malformed += 1
            return None
        stats.valid += 1
        return LogEntry(
            timestamp=timestamp,
            level=data["level"],
            service=data["service"],
            message=data["message"],
            latency_ms=latency,
            raw_line=line
        )

    @classmethod
    def parse_file(cls, filepath: str, stats: Optional[ParseStats] = None) -> List[LogEntry]:
        return list(cls.iter_file(filepath, stats))

    @classmethod
    def iter_file(cls, filepath: str, stats: Optional[ParseStats] = None) -> Iterator[LogEntry]:
        if stats is None:
            stats = ParseStats()
        # Preserve invalid bytes as surrogates so only their lines are rejected.
        with open(filepath, "r", encoding="utf-8-sig", errors="surrogateescape") as file:
            while line := file.readline(MAX_LINE_CHARS + 1):
                if len(line) > MAX_LINE_CHARS and not line.endswith("\n"):
                    stats.oversized += 1
                    while line and not line.endswith("\n"):
                        line = file.readline(MAX_LINE_CHARS + 1)
                    continue
                entry = cls.parse_line(line, stats)
                if entry:
                    yield entry
