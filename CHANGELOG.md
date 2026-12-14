# Changelog

## Unreleased

- Added optional per-service thresholds and healthcare triage checks. Schema 1 gains additive `service_thresholds_ms` and `rca.triage` fields. Anomaly counts include the full valid input.
- Added synthetic LIS, EMR and gateway scenarios. Additional approved service labels now appear literally in reports. Review the mapping and metadata before sharing.

- Added default message redaction and service aliases.
- Added protected report creation, parsing statistics and explicit exit codes.
- Added chronological anomaly summaries and bounded timeline details.
- Added schema version 1, synthetic regression tests and a Windows and Ubuntu CI workflow.
- Added Python packaging and the `medlog-sentinel` command.
