import json
from pathlib import Path
from cli_support import run_cli
import tempfile
import unittest

from src.parser import LogParser


VALID = b"2026-01-01 01:00:00 [ERROR] [LAB-LIS] SECRET [10ms]\n"
BAD_DATE = VALID.replace(b"01-01", b"02-31")
BAD_BYTES = VALID.replace(b"SECRET", b"SECRET\xff")


class ParsingTests(unittest.TestCase):
    def check_reports(self, data, status, valid, malformed=0, unsupported=0, encoding=0, blank=0):
        rejected = malformed + unsupported + encoding
        counts = dict(valid=valid, malformed=malformed, unsupported=unsupported,
                      encoding_errors=encoding, blank=blank, rejected=rejected,
                      skipped=blank + rejected, total=valid + rejected + blank, oversized=0)
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "SECRET.log"
            source.write_bytes(data)
            for fmt in ("json", "markdown"):
                result = run_cli(source, "--format", fmt)
                self.assertEqual(result.returncode, {"invalid": 1, "partial": 3}.get(status, 0))
                self.assertNotIn("SECRET", result.stdout + result.stderr)
                self.assertEqual(result.stderr, (
                    f"Warning: rejected {rejected} of {counts['total']} lines.\n" if rejected else ""
                ))
                if fmt == "json":
                    report = json.loads(result.stdout)
                    self.assertEqual(report["schema_version"], 1)
                    self.assertEqual("latency_metrics" in report, bool(valid))
                    self.assertEqual(report["status"], status)
                    self.assertEqual(report["total_logs"], valid)
                    self.assertEqual(report["parsing"], counts)
                else:
                    self.assertIn("**Schema version:** 1", result.stdout)
                    self.assertIn(f"**Report status:** {status}", result.stdout)
                    for key, value in counts.items():
                        self.assertIn(f"{key}: {value}", result.stdout)
            self.assertEqual(source.read_bytes(), data)

    def test_partial(self):
        self.check_reports(VALID + BAD_DATE + b"SECRET\n" + VALID, "partial", 2, 1, 1)

    def test_encoding_and_blank(self):
        self.check_reports(b"\xef\xbb\xbf" + VALID + BAD_BYTES + b" \r\n" + VALID,
                           "partial", 2, encoding=1, blank=1)

    def test_invalid(self):
        self.check_reports(BAD_DATE + BAD_BYTES + b"2026-01-01 SECRET", "invalid", 0, 2, encoding=1)
        self.assertIsNone(LogParser.parse_line(BAD_DATE.decode()))

    def test_empty(self):
        self.check_reports(b"", "empty", 0)
        self.check_reports(b"\n \t", "empty", 0, blank=2)

    def test_valid(self):
        self.check_reports(VALID, "ok", 1)
