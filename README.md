<img src="assets/banner.png" width="100%" alt="MedLog-Sentinel — Local log analysis and incident triage for healthcare systems">

[![CI on main](https://github.com/Hikioxo/medlog-sentinel/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Hikioxo/medlog-sentinel/actions/workflows/tests.yml)
[![Python 3.11–3.14](https://img.shields.io/badge/Python-3.11%E2%80%933.14-3776AB)](.github/workflows/tests.yml)
[![MIT license](https://img.shields.io/badge/license-MIT-16825D)](LICENSE)
[![v0.1.0 pre-release](https://img.shields.io/badge/v0.1.0-pre--release-D97706)](https://github.com/Hikioxo/medlog-sentinel/releases/tag/v0.1.0)

# MedLog-Sentinel

**MedLog-Sentinel** is a lightweight command-line diagnostic utility designed for Application Support Engineers and Site Reliability teams managing Hospital Information Management Systems (HIMS) and Laboratory Information Systems (LIS).

It summarizes structured logs in Markdown or JSON to support incident triage and root cause analysis (RCA).

## Install

MedLog-Sentinel 0.1.0 requires Python 3.11 or later and has no external runtime dependencies. Use an activated virtual environment. CI targets Python 3.11 through 3.14 on Windows and Ubuntu. See [CONTRIBUTING.md](CONTRIBUTING.md) for validation instructions.

From a checkout with setuptools 65.5+ and wheel 0.40+ already available, install offline with

```sh
python -m pip install --no-index --no-deps --no-build-isolation .
```

Alternatively, download the wheel and `SHA256SUMS.txt` from the [v0.1.0 release](https://github.com/Hikioxo/medlog-sentinel/releases/tag/v0.1.0). Verify the wheel's SHA-256 against the corresponding entry before installing.

```sh
python -m pip install --no-index --no-deps ./medlog_sentinel-0.1.0-py3-none-any.whl
medlog-sentinel --help
```

## Try synthetic data

Save these invented lines as UTF-8 in `demo.log`. Sample files are excluded from distributions.

```text
2026-01-01 08:00:00 [INFO] [LAB-LIS] Synthetic lookup [120ms]
2026-01-01 08:00:03 [ERROR] [EMR-API] Synthetic timeout [1500ms]
```

Use one record per line with a local timestamp to the second, uppercase level, service containing uppercase letters, digits or hyphens, message and integer milliseconds. Separate fields with one space.

```sh
medlog-sentinel -f demo.log
medlog-sentinel -f demo.log -t 1500 --format json -o demo.log.report.json
```

Markdown goes to stdout by default. The second command requires a new destination. Expect two records, one ERROR, 810 ms average latency and one breach at the default 1500 ms threshold. The timeline contains one redacted event. From a checkout you can replace `medlog-sentinel` with `python main.py`.

## Key Features
- **Latency:** Counts records at or above the configured millisecond threshold.
- **Subsystem Hotspot Detection:** Aggregates `ERROR` and `CRITICAL` events by service module (e.g., `EMR-API`, `LAB-LIS`, `DB-POOL`).
- **Reporting:** Review Markdown and JSON diagnostics before sharing them.

## Healthcare incident triage

The CLI combines local processing, default redaction and service-specific thresholds. Use it during handover to distinguish LIS errors from slow EMR requests, or to decide which gateway metrics to inspect. Markdown supports human review and JSON exposes the same observations in `rca.triage`. No external AI service is involved.

Run these synthetic scenarios from the checkout. Add `--format json` for structured output.

```sh
python main.py -f examples/lis.txt --service-threshold LAB-LIS=800
python main.py -f examples/emr.txt --service-threshold EMR-API=1000
python main.py -f examples/gateway.txt --service-threshold GATEWAY=2000
```

Each file has three valid records and two anomalies. The thresholds are illustrative. Errors include CRITICAL records.

| Service | Area | Threshold (ms) | Errors | Breaches | Timeout markers | Suggested check |
|---|---|---:|---:|---:|---:|---|
| LAB-LIS | LIS | 800 | 2 | 1 | 0 | Compare result queues and acknowledgements |
| EMR-API | SIMRS/HIS | 1000 | 0 | 2 | 0 | Compare application and dependency timings |
| GATEWAY | integration | 2000 | 2 | 1 | 1 | Compare upstream timings and client timeout settings |

Repeat `--service-threshold SERVICE=MS` for distinct services. Other services use `-t` (1500 ms by default). Overrides require exact approved labels and nonnegative integer milliseconds. Unknown or duplicate labels in overrides cause exit 2.

| Area | Exact service labels |
|---|---|
| SIMRS/HIS | SIMRS, HIS, EMR-API, AUTH-SVC |
| LIS | LAB-LIS, LIS |
| pharmacy | PHARMACY |
| billing | BILLING |
| integration | GATEWAY, INTEGRATION |
| database | DB-POOL |

Areas are local routing assumptions. Unknown services stay aliased and unclassified. A timeout marker is counted only when an anomalous message starts with the exact token `TIMEOUT` followed by a space or the message end. The marker alone never creates an anomaly. The report retains only the count. A slow request alone cannot establish a timeout. Counts overlap and include anomalies beyond the timeline limit. Suggested checks are prompts for investigation. They do not establish an outage, a root cause or patient impact.

## Default redaction

The analyzer drops raw lines and replaces every message with `[REDACTED]` before aggregation. This also removes useful free-text details. Only service names in `src/redaction.py` pass through. Other services receive numbered aliases in first-seen order within each report. Unknown levels become `OTHER`. CLI messages omit file paths and invalid argument values. Use the analyzer before calling the formatters, which trust their input.

Timestamps, latency, event patterns and known labels can still identify activity. Review reports before sharing. Original files and parsed entries in memory contain unfiltered data. Protect them and keep local inputs in `local_logs/` and reports in `reports/`. Git ignore rules do not protect tracked files or history.

The four events in `sample_logs/simrs_server.log` were written from scratch as synthetic examples of normal, error, slow and critical events.

## Interpreting diagnostics

Every valid line counts once, including identical lines because the format lacks unique event IDs. The breach percentage uses all valid records as its denominator. It cannot establish contractual SLA compliance. A slow ERROR counts toward both metrics and appears once in the timeline.

Timestamps share an assumed local clock. Equal timestamps retain file order. The observed anomaly span runs from the first to the last error, critical event or threshold breach. A single observation spans zero seconds. Without anomalies the span is unavailable. Logs provide no incident boundaries or causal evidence, so incident duration and root cause remain unknown and no suspected causes are inferred.

## Parsing results

Use UTF-8 with an optional initial BOM. Both reports include parsing counts and a status. Each line counts once toward `total = valid + rejected + blank`. Whitespace-only lines count as blank. The skipped count includes blank and rejected lines.

Rejected lines contain invalid UTF-8 (`encoding_errors`), start with YYYY-MM-DD but fail validation (`malformed`), or lack that prefix (`unsupported`). This prefix rule is a heuristic. Rejections produce a count-only warning on stderr. The CLI writes the report even for invalid input.

| Status | Meaning | Exit on successful reporting |
|---|---|---|
| ok | Valid records without rejections | 0 |
| partial | Some records rejected or timeline details omitted | 3 |
| empty | Empty or blank-only input | 0 |
| invalid | Rejections without valid records | 1 |

## CLI limits and failures

Use a nonnegative integer threshold. Exit 2 indicates invalid arguments, 1 also covers file and reporting errors, and 130 indicates interruption. Exit 3 includes a usable report. A line longer than 65,536 decoded characters excluding its line ending is rejected once as `oversized`. The timeline retains the earliest 1,000 anomalies. Both formats report omitted details. Aggregates cover every valid record. CLI memory also depends on distinct services.

Use a new output path in a trusted directory. The CLI stages and syncs the report there, then publishes it without replacing existing files. Windows uses rename and Linux tries renameat2 with no replacement. Other systems or unavailable Linux support require safe hard links. If safe publication fails, the CLI reports failure. A forced termination can leave a temporary file.

## Regression tests and CI

From the repository root, run the standard-library suite with Python 3.11–3.14.

```sh
python -B -m unittest discover -s tests -p "test_*.py" -v
```

Tests use synthetic data and temporary directories. Platform-specific checks skip when unavailable. The suite covers privacy, parser counts, CLI exits, file publication and diagnostic accuracy. The report contract in `src/contracts.py` defines schema version 1. CLI JSON includes `schema_version`, `status` and `parsing` even without valid records. Empty and invalid reports omit latency and timeline fields.

`.github/workflows/tests.yml` runs the same command on pushes and pull requests across Ubuntu and Windows for each target Python minor version. Jobs use read-only repository access, pinned actions, no persisted checkout credentials and a ten-minute timeout. No application dependencies or secrets are required.

## Project documents

Read [contribution guidelines](CONTRIBUTING.md), [private vulnerability reporting](SECURITY.md), the [changelog](CHANGELOG.md) and the [release checklist](RELEASE_CHECKLIST.md). The project uses the [MIT license](LICENSE).
