# OSS release readiness

**Unreleased.** Keep the following items open until evidence is recorded for the release candidate.

## Security and privacy

### R0.1 maintainer confirmation

- [x] **PASS** Maintainer confirmed all historical identifiers flagged in `sample_logs/simrs_server.log` lines 1–2, 6 and 9 were synthetic.
- [x] **PASS** Maintainer confirmed rights holders permit publication of historical repository content.
- [x] **PASS** Maintainer confirmed permission to publish author and committer contact metadata.
- [x] **PASS** Maintainer confirmed GitHub Private Vulnerability Reporting is enabled.

### Release controls

- [x] Reviewed tracked content, reachable history and development archives. Maintainer confirmed synthetic provenance and publication permissions.
- [ ] Confirm the expanded service allowlist, residual metadata, trusted output directory assumptions and temporary file cleanup risks are acceptable.

## Validation and distribution

- [x] Local Windows Python 3.11.9 regression run at P8. 25 passed, two POSIX/Linux tests skipped. The three synthetic scenarios matched the README in Markdown and JSON.
- [ ] Verify action pins and record the candidate commit and successful GitHub Actions run links for all eight Windows and Ubuntu jobs, Python 3.11 through 3.14. Remote results are pending. Confirm Linux no-replace, fallback and symlink race checks actually ran.
- [ ] Verify supported filesystems and interpreters. Document unsupported combinations. No evidence yet for other platforms.
- [ ] Select a release version, update the unreleased changelog and rebuild sdist and wheel from the approved clean tree. Check license, metadata and contents against an allowlist. Exclude logs, reports, credentials, tests, examples and internal checkpoints. Record hashes.
- [ ] Install the candidate wheel offline in fresh environments outside the checkout. Check help, both report formats, thresholds, privacy and overwrite refusal. P7 tested a development build before P8.
- [ ] Obtain explicit release approval before tagging or publishing.

## Reproducing the earlier memory measurement

P5 measured Windows peak working sets of 20,193,280 and 20,283,392 bytes for 100,000 and 1,000,000 records respectively. These are historical observations. P8 did not repeat the benchmark. For a comparable run, save the following as a local scratch script at the checkout root and run it in separate Python processes with arguments `100000` and `1000000`. Compare peak bytes with a target ratio of at most 2. Keep the number of distinct services fixed. Service cardinality can increase memory use.

```python
import json, os, subprocess, sys, tempfile
from pathlib import Path
from src.cli import main

n = int(sys.argv[1])
assert n in (100000, 1000000)
with tempfile.TemporaryDirectory() as folder:
    source = Path(folder) / "synthetic.log"
    output = Path(folder) / "report.json"
    chunk = b"2026-01-01 00:00:00 [ERROR] [LAB-LIS] synthetic [1500ms]\n" * 1000
    with source.open("wb") as stream:
        for _ in range(n // 1000):
            stream.write(chunk)
    sys.argv = ["medlog-sentinel", "-f", str(source), "-o", str(output), "--format", "json"]
    try:
        main()
    except SystemExit as result:
        assert result.code == 3
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["total_logs"] == report["parsing"]["total"] == n
    assert report["latency_metrics"]["threshold_breaches"] == report["failing_services"]["LAB-LIS"] == n
    assert len(report["critical_events"]) == 1000 and report["details_omitted"] == n - 1000
    subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                    f"(Get-Process -Id {os.getpid()}).PeakWorkingSet64"], check=True)
```
