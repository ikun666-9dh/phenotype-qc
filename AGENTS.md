\# AGENTS.md



\## Project goal

Build a small Python CLI called `phenotype\_qc` that validates phenotype/sample tables.



\## Environment

\- Use Python 3.11 if available.

\- Prefer a minimal dependency set.

\- Use Windows-friendly commands (PowerShell) unless a Bash command is clearly better.



\## Inputs and outputs

\- Input files live under `data/`

\- Generated outputs must go to `reports/`

\- Do not modify the original input files



\## MVP requirements

\- Accept CSV or TSV input

\- Detect delimiter automatically

\- Report row count and column count

\- Report missing values per column

\- Report duplicate sample IDs for `sample\_id`

\- Report non-numeric values in numeric trait columns

\- Write a Markdown report to `reports/`



\## Engineering rules

\- Keep the code simple and readable

\- Add a small smoke test with pytest

\- Add a short README with usage examples

\- Ask before adding extra dependencies beyond pandas and pytest



\## Done when

\- `python src/phenotype\_qc.py --input data/example.tsv --out reports/report.md` runs successfully

\- `pytest -q` passes

\- README explains how to run the tool

## v0.2 upgrade goals
The tool now needs to support:
- a schema JSON file
- a genotype sample list text file
- batch processing of a directory
- machine-readable outputs in addition to Markdown

## New behavior
- `--input` can be a file or a directory
- `--schema` points to a JSON file describing required columns and value rules
- `--sample-list` points to a text file with one sample ID per line
- write:
  - a Markdown report
  - a summary JSON
  - issue detail TSV files under `reports/issues/`

## Quality bar
- Keep dependencies minimal
- Prefer standard library + pandas + pytest
- Keep CLI backward compatible if possible
- Use clear error messages for bad schema, missing columns, and bad paths
- Add tests for:
  - single file mode
  - directory mode
  - sample list mismatch
  - allowed-value violations

## Safety
- Never overwrite input files
- Never delete files automatically
- Ask before changing command-line flags that already worked in v0.1
# AGENTS.md

## Project goal
Build and maintain a small phenotype QC CLI for phenotype/sample tables.

## Project commands
- Main run:
  `python src/phenotype_qc.py --input data/example.tsv --report-out reports/report.md --summary-out reports/summary.json --detail-dir reports/issues`
- Tests:
  `pytest -q`

## Current scope
- single-file and directory input
- schema-based validation
- genotype sample list comparison
- Markdown + JSON + TSV outputs

## Constraints
- Do not modify input files
- Keep outputs under reports/
- Keep dependencies minimal
- Preserve CLI coherence
- Prefer backward compatibility

## Done means
- relevant tests pass
- README usage is accurate
- outputs are generated correctly
- limitations are stated honestly

## Review
Use code_review.md as the review checklist for /review.


