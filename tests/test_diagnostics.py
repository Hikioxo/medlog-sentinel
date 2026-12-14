import json
from pathlib import Path
from cli_support import run_cli
import tempfile
import unittest

from src.analyzer import LogAnalyzer
from src.parser import LogParser
from src.reporter import IncidentReporter


LATE = "2026-02-01 00:00:10 [ERROR] [LAB-LIS] SECRET [1501ms]"
EARLY = "2026-01-31 23:59:50 [INFO] [EMR-API] SECRET [1500ms]"
TIED = "2026-01-31 23:59:50 [CRITICAL] [LAB-LIS] SECRET [1499ms]"


class DiagnosticsTests(unittest.TestCase):
    def test_partial_reversed_boundary_and_ties(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "synthetic.log"
            path.write_text("\n".join([LATE, EARLY, "SECRET", TIED]), encoding="utf-8")
            outputs = []
            for fmt in ("json", "markdown"):
                run = run_cli(path, "-t", "1500", "--format", fmt)
                self.assertEqual(run.returncode, 3)
                self.assertNotIn("SECRET", run.stdout + run.stderr)
                outputs.append(run.stdout)
        report, md = json.loads(outputs[0]), outputs[1]
        start, end = "2026-01-31T23:59:50", "2026-02-01T00:00:10"
        self.assertEqual(report["status"], "partial")
        self.assertEqual(report["time_range"], {"start": start, "end": end})
        self.assertEqual(report["threshold_ms"], 1500)
        self.assertEqual(report["latency_metrics"], dict(
            average_ms=1500.0, max_ms=1501, max_service="LAB-LIS",
            threshold_breaches=2, breach_percent=66.67))
        self.assertEqual(report["failing_services"], {"LAB-LIS": 2})
        self.assertEqual([(e["time"], e["level"]) for e in report["critical_events"]],
                         [(start, "INFO"), (start, "CRITICAL"), (end, "ERROR")])
        self.assertEqual(report["rca"]["observed"], dict(
            error_or_critical_records=2, anomaly_records=3, anomaly_span_seconds=20))
        self.assertEqual(report["rca"]["suspected_causes"], [])
        self.assertIsNone(report["rca"]["root_cause"])
        self.assertIsNone(report["incident_duration_seconds"])
        for expected in (">= 1500 ms", "1500.0 ms", "1501 ms", "2 events", "66.67%",
                         "span (seconds): 20", "Root cause: unknown", "Incident duration: unknown"):
            self.assertIn(expected, md)
        self.assertLess(md.index(f"| {start} | **INFO**"), md.index(f"| {start} | **CRITICAL**"))
        self.assertEqual(md.count(f"| {end} | **ERROR**"), 1)

    def test_identical_records(self):
        entry = LogParser.parse_line(LATE)
        report = LogAnalyzer([entry, entry]).run_diagnostics()
        self.assertEqual(report["failing_services"], {"LAB-LIS": 2})
        self.assertEqual(len(report["critical_events"]), 2)
        self.assertEqual(report["rca"]["observed"]["anomaly_span_seconds"], 0)
        self.assertEqual(report["latency_metrics"]["breach_percent"], 100)

    def test_empty_and_no_anomalies(self):
        empty = LogAnalyzer([], 2000).run_diagnostics()
        self.assertIsNone(empty["rca"]["observed"])
        self.assertNotIn("latency_metrics", empty)
        self.assertIn(">= 2000 ms", IncidentReporter.to_markdown(empty))
        report = LogAnalyzer([LogParser.parse_line(EARLY)], 2000).run_diagnostics()
        self.assertEqual(report["latency_metrics"]["breach_percent"], 0)
        self.assertIsNone(report["rca"]["observed"]["anomaly_span_seconds"])
        self.assertEqual(report["critical_events"], [])
