import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from src import cli as main
from src.analyzer import MAX_DETAILS
from src.parser import MAX_LINE_CHARS


LINE = "2026-01-02 01:00:00 [ERROR] [LAB-LIS] SECRET [1500ms]\n"


class ResilienceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source = self.root / "SECRET.log"
        self.source.write_text(LINE, encoding="utf-8")
        self.output = self.root / "SECRET.json"

    def cli(self, code, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        argv = ["main", "-f", str(self.source), "--format", "json", *map(str, args)]
        with patch("sys.argv", argv), redirect_stdout(stdout), redirect_stderr(stderr):
            if code:
                with self.assertRaises(SystemExit) as caught:
                    main.main()
                self.assertEqual(caught.exception.code, code)
                self.assertTrue(stderr.getvalue())
            else:
                main.main()
        self.assertNotIn("SECRET", stdout.getvalue() + stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())
        return stdout.getvalue()

    def test_arguments_and_paths(self):
        self.cli(2, "-t", "-1")
        self.cli(2, "-o", "")
        self.cli(1, "-f", self.root)
        self.cli(1, "-f", "SECRET\0bad")
        self.cli(1, "-f", self.output)
        self.assertEqual(json.loads(self.cli(0, "-t", "0"))["threshold_ms"], 0)

    def test_permission_and_interruption_cleanup(self):
        for error, code in [(PermissionError("SECRET"), 1), (KeyboardInterrupt(), 130)]:
            with patch("src.cli.os.fsync", side_effect=error):
                self.cli(code, "-o", self.output)
            self.assertEqual(list(self.root.iterdir()), [self.source])
        with patch("src.cli.publish_new", side_effect=OSError("SECRET")):
            self.cli(1, "-o", self.output)
        self.assertEqual(list(self.root.iterdir()), [self.source])

    def test_publish_race(self):
        staged = self.root / "staged"
        staged.write_bytes(b"new")
        with self.assertRaises(OSError):
            main.publish_new(staged, self.source)
        self.assertEqual(self.source.read_text(encoding="utf-8"), LINE)

    @unittest.skipUnless(os.name == "nt", "Windows rename")
    def test_no_hardlink(self):
        with patch("src.cli.os.link", side_effect=PermissionError("SECRET")):
            self.cli(0, "-o", self.output)
        self.assertEqual(json.loads(self.output.read_text())["total_logs"], 1)
        self.assertEqual(set(self.root.iterdir()), {self.source, self.output})

    def test_line_and_detail_limits(self):
        early = LINE.replace("01-02", "01-01")
        self.source.write_text("X" * (MAX_LINE_CHARS * 3) + LINE + LINE * MAX_DETAILS + early,
                               encoding="utf-8")
        report = json.loads(self.cli(3))
        self.assertEqual(report["parsing"]["oversized"], 1)
        self.assertEqual(report["parsing"]["total"], MAX_DETAILS + 2)
        self.assertEqual(report["details_omitted"], 1)
        self.assertEqual(report["latency_metrics"]["threshold_breaches"], MAX_DETAILS + 1)
        self.assertEqual(len(report["critical_events"]), MAX_DETAILS)
        self.assertEqual(report["critical_events"][0]["time"], "2026-01-01T01:00:00")
        self.assertIn("Details omitted: 1", self.cli(3, "--format", "markdown"))
