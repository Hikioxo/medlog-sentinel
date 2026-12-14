import argparse
import os
import sys
import tempfile
from pathlib import Path
from .parser import LogParser, ParseStats
from .analyzer import LogAnalyzer
from .reporter import IncidentReporter
from .redaction import KNOWN_SERVICES


def service_threshold(value: str) -> tuple[str, int]:
    name, _, milliseconds = value.partition("=")
    if name not in KNOWN_SERVICES or not milliseconds.isascii() or not milliseconds.isdecimal():
        raise ValueError
    return name, int(milliseconds)

class PrivateArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid arguments. Use --help for usage.\n")


def fail(message: str, code: int = 1):
    print(message, file=sys.stderr)
    sys.exit(code)


def main():
    try:
        run_cli()
    except KeyboardInterrupt:
        fail("Interrupted.", 130)
    except (OSError, ValueError, OverflowError):
        fail("Cannot read input or write report. Check paths and permissions.")


def run_cli():
    parser = PrivateArgumentParser(
        prog="medlog-sentinel",
        description="MedLog-Sentinel: Automated Log Analyzer & RCA Generator for Healthcare Systems."
    )
    parser.add_argument(
        "-f", "--file",
        required=True,
        help="Path to the application log file to analyze."
    )
    parser.add_argument(
        "-t", "--threshold",
        type=int,
        default=1500,
        help="Default latency threshold in milliseconds (default: 1500ms)."
    )
    parser.add_argument(
        "--service-threshold", action="append", type=service_threshold, default=[],
        metavar="SERVICE=MS", help="Override a known service threshold. Repeat for distinct services."
    )
    parser.add_argument(
        "--format",
        choices=["markdown", "json"],
        default="markdown",
        help="Output format for the diagnostic report (default: markdown)."
    )
    parser.add_argument(
        "-o", "--output",
        help="Optional new report file. Existing paths are never overwritten."
    )

    args = parser.parse_args()
    if len(dict(args.service_threshold)) != len(args.service_threshold):
        parser.error("Duplicate service")
    if args.threshold < 0 or not args.file or args.output == "":
        parser.error("Invalid argument")
    generate_report(args)


def generate_report(args):
    log_path = Path(args.file)

    if not log_path.is_file():
        fail("Input must be a readable regular file.")

    stats = ParseStats()
    entries = LogParser.iter_file(str(log_path), stats)
    analyzer = LogAnalyzer(entries, args.threshold, dict(args.service_threshold))
    diagnostics = analyzer.run_diagnostics()
    omitted = diagnostics["details_omitted"]
    diagnostics["status"] = "partial" if omitted else stats.status
    diagnostics["parsing"] = counts = stats.summary()
    if counts["rejected"]:
        print(f"Warning: rejected {counts['rejected']} of {counts['total']} lines.", file=sys.stderr)
    if omitted:
        print(f"Warning: omitted {omitted} timeline details.", file=sys.stderr)

    if args.format == "json":
        report_content = IncidentReporter.to_json(diagnostics)
    else:
        report_content = IncidentReporter.to_markdown(diagnostics)

    if args.output:
        out_path = Path(args.output)
        try:
            write_report(out_path, report_content)
        except FileExistsError:
            fail("Output already exists. Choose a new file.")
        except (OSError, ValueError):
            fail("Cannot safely save report. Check permissions and filesystem support.")
        print("[+] Diagnostic report saved.")
    else:
        print(report_content)
    sys.stdout.flush()
    if diagnostics["status"] == "invalid":
        sys.exit(1)
    if diagnostics["status"] == "partial":
        sys.exit(3)


def publish_new(temporary: Path, destination: Path) -> None:
    if os.name == "nt":
        # Windows rename refuses existing names. POSIX rename would replace them.
        os.rename(temporary, destination)
        return
    if sys.platform.startswith("linux"):
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        if hasattr(libc, "renameat2"):
            # AT_FDCWD, RENAME_NOREPLACE
            if libc.renameat2(-100, os.fsencode(temporary), -100, os.fsencode(destination), 1) == 0:
                return
            import errno
            code = ctypes.get_errno()
            if code not in (errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP):
                raise OSError(code, "Cannot publish report")
    os.link(temporary, destination)


def write_report(destination: Path, content: str) -> None:
    if os.name == "nt" and (":" in str(destination)[len(destination.drive):] or destination.is_reserved()):
        raise ValueError("Invalid destination")
    if os.path.lexists(destination):
        raise FileExistsError
    staged = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=destination.parent, delete=False
    )
    temporary = Path(staged.name)
    try:
        with staged:
            staged.write(content)
            staged.flush()
            os.fsync(staged.fileno())
        publish_new(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
