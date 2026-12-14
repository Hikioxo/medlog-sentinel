# MedLog-Sentinel 0.1.0

Use the local CLI to triage structured service logs with per-service latency thresholds. Markdown and schema 1 JSON reports include parsing counts, chronological anomalies and suggested checks. Try the synthetic LIS, EMR and gateway examples in the repository.

With Python 3.11 or later, verify the wheel against `SHA256SUMS.txt`, then run

```sh
python -m pip install --no-index --no-deps ./medlog_sentinel-0.1.0-py3-none-any.whl
medlog-sentinel --help
```

Exit code 3 indicates a partial report. Messages are redacted by default, but timestamps and service labels can still be sensitive. Review reports before sharing. Suggested checks do not establish a root cause.
