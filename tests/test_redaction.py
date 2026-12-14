import json
from pathlib import Path
from cli_support import run_cli
import tempfile
import unittest

from src.analyzer import LogAnalyzer
from src.parser import LogParser


MARKERS = ("FAKEPATIENT", "FAKESECRET", "PRIVATE-123", "PRIVATE-456", "FAKELEVEL")
DATA = "".join(
    f"2026-01-01 08:00:00 [{level}] [{service}] FAKEPATIENT token=FAKESECRET [{ms}ms]\n"
    for level, service, ms in [
        ("ERROR", "PRIVATE-123", 5),
        ("CRITICAL", "PRIVATE-123", 10),
        ("INFO", "PRIVATE-456", 1700),
        ("FAKELEVEL", "LAB-LIS", 1600),
    ]
) + "broken FAKEPATIENT FAKESECRET PRIVATE-123\n"


class RedactionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source = Path(folder.name) / "FAKEPATIENT.log"
        self.source.write_text(DATA, encoding="utf-8")

    def check_private(self, text):
        for marker in MARKERS:
            self.assertNotIn(marker, text)

    def cli(self, *args, code=3):
        result = run_cli(self.source, *args)
        self.check_private(result.stdout + result.stderr)
        self.assertEqual(result.returncode, code)
        return result.stdout

    def test_projection_preserves_original_and_metrics(self):
        entries = LogParser.parse_file(str(self.source))
        analyzer = LogAnalyzer(entries)
        report = analyzer.run_diagnostics()
        self.check_private(json.dumps(report))
        self.assertTrue(all(e.raw_line == "" for e in analyzer.entries))
        self.assertIn("FAKESECRET", entries[0].raw_line)
        self.assertEqual(report["failing_services"], {"service-1": 2})
        self.assertEqual(report["latency_metrics"]["max_service"], "service-2")
        self.assertEqual(report["latency_metrics"]["threshold_breaches"], 2)
        self.assertEqual(report["level_distribution"]["OTHER"], 1)

    def test_output_paths(self):
        original = self.source.read_bytes()
        for fmt in ("markdown", "json"):
            output = self.source.with_name("FAKESECRET." + fmt)
            stdout = self.cli("--format", fmt)
            self.cli("--format", fmt, "-o", str(output))
            saved = output.read_text(encoding="utf-8")
            self.check_private(saved)
            self.assertEqual(stdout.rstrip(), saved.rstrip())
            self.assertEqual(saved.count("[REDACTED]"), 4)
            self.assertIn("LAB-LIS", saved)
            self.assertIn("1700", saved)
            self.cli("--format", fmt, "-o", str(self.source), code=1)
            self.assertEqual(self.source.read_bytes(), original)

    def test_private_errors(self):
        self.cli("-t", "FAKESECRET", code=2)
        self.source.write_text(DATA.replace("01-01", "02-31"), encoding="utf-8")
        for fmt in ("markdown", "json"):
            self.cli("--format", fmt, code=1)
        self.source.unlink()
        self.cli(code=1)
