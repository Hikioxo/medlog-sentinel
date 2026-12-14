import json
from pathlib import Path
import unittest

from cli_support import run_cli
from src.analyzer import LogAnalyzer
from src.parser import LogParser


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class TriageTests(unittest.TestCase):
    def test_synthetic_scenarios(self):
        cases = [
            ("lis", "LAB-LIS", "LIS", 800, 2, 1, 0),
            ("emr", "EMR-API", "SIMRS/HIS", 1000, 0, 2, 0),
            ("gateway", "GATEWAY", "integration", 2000, 2, 1, 1),
        ]
        for name, service, area, threshold, errors, breaches, timeouts in cases:
            with self.subTest(name=name):
                args = (EXAMPLES / f"{name}.txt", "--service-threshold", f"{service}={threshold}")
                md = run_cli(*args)
                raw = run_cli(*args, "--format", "json")
                for result in (md, raw):
                    self.assertEqual(result.returncode, 0)
                    for marker in ("FAKE-PATIENT", "DEMO-SECRET"):
                        self.assertNotIn(marker, result.stdout + result.stderr)
                report = json.loads(raw.stdout)
                self.assertEqual(report["total_logs"], 3)
                self.assertEqual(report["latency_metrics"]["threshold_breaches"], breaches)
                self.assertIsNone(report["rca"]["root_cause"])
                finding, = report["rca"]["triage"]
                self.assertEqual((finding["service"], finding["area"], finding["threshold_ms"]),
                                 (service, area, threshold))
                self.assertEqual((finding["anomalies"], finding["errors"], finding["breaches"],
                                  finding["timeout_markers"]), (2, errors, breaches, timeouts))
                self.assertIn(f"{area} (`{service}`)", md.stdout)
                self.assertIn(f"breaches at >= {threshold} ms: {breaches}", md.stdout)
                self.assertIn(f"timeout markers: {timeouts}", md.stdout)
                self.assertEqual(len(finding["checks"]), 1 + timeouts)
                for check in finding["checks"]:
                    self.assertIn(check, md.stdout)

    def test_areas_and_fallback(self):
        entries = [LogParser.parse_line(
            f"2026-01-01 00:00:00 [ERROR] [{service}] no TIMEOUT [100ms]"
        ) for service in ("PHARMACY", "BILLING", "DB-POOL", "PRIVATE-LIS")]
        report = LogAnalyzer(entries, 100, {"DB-POOL": 101, "PHARMACY": 200}).run_diagnostics()
        findings = report["rca"]["triage"]
        self.assertEqual([f["area"] for f in findings], ["pharmacy", "billing", "database", "unknown"])
        self.assertEqual([f["breaches"] for f in findings], [0, 1, 0, 1])
        self.assertFalse(any(f["timeout_markers"] for f in findings))
        self.assertNotIn("PRIVATE-LIS", json.dumps(report))

    def test_private_override_rejected(self):
        result = run_cli(EXAMPLES / "lis.txt", "--service-threshold", "PRIVATE-LIS=123")
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("PRIVATE-LIS", result.stderr + result.stdout)
