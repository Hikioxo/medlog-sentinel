import hashlib
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from cli_support import run_cli
from src.cli import publish_new, write_report


def digest(path):
    return hashlib.sha256(path.read_bytes()).digest()


class IntegrityTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.source = self.root / "PRIVATE.log"
        self.source.write_bytes(
            b"2026-01-01 08:00:00 [ERROR] [LAB-LIS] PRIVATE | <b> \x1b[31m [5ms]\n"
        )
        self.original = digest(self.source)

    def reject(self, target):
        result = run_cli(self.source, "-o", target)
        self.assertEqual(result.returncode, 1)
        self.assertFalse(result.stdout)
        self.assertTrue(result.stderr)
        self.assertNotIn("PRIVATE", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(digest(self.source), self.original)

    def test_source_and_resolved_path(self):
        self.reject(self.source)
        child = self.root / "child"
        child.mkdir()
        self.reject(child / ".." / self.source.name)

    def test_hardlink(self):
        alias = self.root / "alias"
        os.link(self.source, alias)
        self.reject(alias)
        self.assertTrue(alias.samefile(self.source))

    def test_symlink(self):
        alias = self.root / "symbolic"
        try:
            alias.symlink_to(self.source)
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314:
                self.skipTest("Windows symlink privilege unavailable")
            raise
        self.reject(alias)
        self.assertTrue(alias.is_symlink())
        self.assertTrue(alias.samefile(self.source))

    def test_existing_and_missing_parent(self):
        existing = self.root / "saved"
        existing.write_bytes(b"previous report")
        before = digest(existing)
        self.reject(existing)
        self.assertEqual(digest(existing), before)
        self.reject(self.root / "missing" / "out")
        self.assertEqual(set(self.root.iterdir()), {self.source, existing})

    @unittest.skipUnless(os.name == "posix", "POSIX symlink race")
    def test_dangling_link_created_during_publication(self):
        destination = self.root / "out"
        missing = self.root / "missing"

        def race(staged, target):
            target.symlink_to(missing)
            publish_new(staged, target)

        with patch("src.cli.publish_new", side_effect=race), self.assertRaises(FileExistsError):
            write_report(destination, "synthetic")
        self.assertTrue(destination.is_symlink())
        self.assertFalse(missing.exists())
        self.assertEqual(set(self.root.iterdir()), {self.source, destination})
        self.assertEqual(digest(self.source), self.original)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux fallback")
    def test_link_fallback_without_renameat2(self):
        output = self.root / "out"
        with patch("ctypes.CDLL", return_value=object()):
            write_report(output, "synthetic")
            self.assertEqual(output.read_text(), "synthetic")
            with self.assertRaises(FileExistsError):
                publish_new(output, self.source)
            with patch("src.cli.os.link", side_effect=PermissionError), self.assertRaises(PermissionError):
                write_report(self.root / "blocked", "synthetic")
        self.assertEqual(set(self.root.iterdir()), {self.source, output})
        self.assertEqual(digest(self.source), self.original)

    def test_failed_flush_leaves_no_report(self):
        with patch("src.cli.os.fsync", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                write_report(self.root / "out", "synthetic")
        self.assertEqual(list(self.root.iterdir()), [self.source])
        self.assertEqual(digest(self.source), self.original)

    def test_markdown_cells(self):
        result = run_cli(self.source)
        self.assertEqual(result.returncode, 0)
        output = result.stdout
        rows = [line for line in output.splitlines() if line.startswith("|")]
        self.assertEqual([line.count("|") for line in rows], [6, 6, 6])
        for marker in ("PRIVATE", "<b>", "\x1b"):
            self.assertNotIn(marker, output)
        self.assertIn("[REDACTED]", rows[-1])
