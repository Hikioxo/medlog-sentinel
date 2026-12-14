"""Run the CLI against synthetic files in a test-owned directory."""
from pathlib import Path
import subprocess
import sys


CLI = Path(__file__).resolve().parents[1] / "main.py"


def run_cli(source, *args):
    return subprocess.run(
        [sys.executable, "-B", str(CLI), "-f", str(source), *map(str, args)],
        capture_output=True, text=True, timeout=30,
    )
