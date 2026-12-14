# Contributing

Use Python 3.11 or newer in a dedicated environment. Run `python main.py --help` from the checkout. Run the regression suite before submitting changes.

```sh
python -B -m unittest discover -s tests -p "test_*.py" -v
```

Use invented fixtures only. Keep raw logs, reports, patient identifiers, credentials and internal paths out of commits, issues and screenshots. Follow [SECURITY.md](SECURITY.md) for suspected disclosures or vulnerabilities.

Keep changes focused. Include a regression test for fixes, update documentation for CLI or schema changes, and describe tested platforms and skipped checks in the pull request.

## Local packaging

With setuptools 65.5+ and wheel 0.40+ available, build a wheel from a clean checkout.

```sh
python -m pip wheel --no-index --no-deps --no-build-isolation --wheel-dir dist .
```

If the optional build frontend is already available, `python -m build --no-isolation` builds both distribution formats. Inspect the source archive and wheel before sharing. Expect only packaging metadata, license, README and required Python modules as applicable. Reject unexpected files or sensitive content. Install the wheel in a separate environment and run the README examples outside the checkout.
