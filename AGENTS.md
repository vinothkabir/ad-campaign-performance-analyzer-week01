# Repository Guidelines

## Project Structure

The workspace is empty apart from this guide. Use the following layout as you add Python code for the ad campaign analyzer.

- Place the package in `src/ad_campaign_analyzer/`. Separate CSV parsing in `data.py`, performance calculations in `analysis.py`, and command-line handling in `cli.py`.
- Mirror source modules in `tests/`. Keep small, synthetic CSV samples in `tests/fixtures/`.
- Keep original campaign exports in `data/raw/` and generated reports in `reports/`. Add both directories and `.venv/` to `.gitignore` before committing.
- Define package metadata, dependencies, and build settings in `pyproject.toml`.

## Build, Test, and Development Commands

Run these commands from the project root on macOS or Linux.

- `python3 -m venv .venv` creates an isolated Python environment.
- `source .venv/bin/activate` activates it for the current shell.
- `PYTHONPATH=src python -m unittest discover -s tests -v` runs the test suite once `tests/` exists.

No build backend or application entry point is configured yet. Document build and run commands in `README.md` when adding them.

## Coding Style and Naming

Follow PEP 8 with four-space indentation. Use `snake_case` for functions and modules, `PascalCase` for classes, and `UPPER_CASE` for constants. No formatter or linter is configured.

Use Python’s `csv` module to handle quoted counts such as `"4,200"`. Store rates as fractions and format them as percentages for display.

## Testing Guidelines

Use `unittest` and name files `test_<module>.py`. Give each test a descriptive name such as `test_ctr_with_zero_impressions`. Cover missing fields, duplicate campaign IDs, and zero impressions. Use campaigns with unequal impression counts to verify that aggregate click-through rate divides total clicks by total impressions. No coverage threshold is configured.

## Commits and Pull Requests

No Git history is available. Use short, imperative commit subjects such as `Validate campaign IDs during CSV import`.

In each pull request, explain the change, link any related issue, and include the test command and results. For metric changes, show a small input example and the expected calculation.
