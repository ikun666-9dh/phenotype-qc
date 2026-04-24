# GWAS Phenotype Export Contract

This document describes the current tool-specific phenotype export outputs
written by `phenotype_qc` for EMMAX, GCTA, rMVP, and GEMMA.

These exports are optional extensions on top of the normal QC run. They do not
replace the default Markdown / JSON / TSV QC outputs described in
`docs/output_contract.md`.

## Scope

Current GWAS export support is intentionally small:

- single-file `--input` only
- all export outputs must stay under the active `--reports-root`
- one selected `--gwas-out-dir` under that reports root
- quantitative traits must be numeric or missing
- duplicate sample IDs are rejected
- duplicate FID/IID pairs are rejected for EMMAX and GCTA exports

If QC findings are present, the CLI may still write export files successfully
and return exit code `2`, preserving the existing QC exit-code contract.

## CLI Flags

Current export-related flags:

- `--gwas-format emmax|gcta|rmvp|gemma`
- `--gwas-out-dir PATH`
- `--gwas-trait COLUMN` (repeatable)
- `--gwas-sample-id-column COLUMN`
- `--gwas-fid-column COLUMN`
- `--gwas-iid-column COLUMN`
- `--gwas-genotype-order PATH`
- `--gwas-covariate COLUMN` (repeatable, quantitative covariates)
- `--gcta-covar COLUMN` (repeatable, discrete GCTA covariates)
- `--gcta-missing-token NA|-9`

When `--gwas-format` is omitted, the CLI keeps the existing QC-only behavior.

## Identifier Defaults

The active sample ID column defaults to the schema `id_column`.

For EMMAX and GCTA:

- if `--gwas-fid-column` is omitted, `FID` / `FAMID` defaults to the sample ID
- if `--gwas-iid-column` is omitted, `IID` / `INDID` defaults to the sample ID

## Genotype-Order Alignment

`--gwas-genotype-order` currently accepts:

- `.fam`
- `.tfam`
- a plain one-column sample list

When a genotype-order file is provided:

- exported rows follow that order
- phenotype samples not present in the order file are dropped from the export
- order-file samples not present in the phenotype table are emitted with missing
  phenotype/covariate values
- both mismatch sets are recorded in `manifest.json`
- row-level inclusion and drop reasons are recorded in `sample_audit.tsv`

When no genotype-order file is provided, exports preserve the phenotype input
row order.

## Output Layout

Example output tree:

```text
reports/gwas_exports/
  manifest.json
  sample_audit.tsv
  emmax/
    covariates.tsv
    phenotypes/
      ph.pheno.tsv
      eh.pheno.tsv
  gcta/
    phenotypes.tsv
    qcovar.tsv
    covar.tsv
  rmvp/
    phenotypes.tsv
    covariates.tsv
  gemma/
    phenotypes.tsv
```

Paths recorded in `manifest.json` are stored relative to the active
`--reports-root`.

## EMMAX

Current EMMAX phenotype export behavior:

- one phenotype file per selected trait
- no header
- three columns: `FAMID`, `INDID`, phenotype value
- missing phenotype values are written as `NA`

Current EMMAX covariate export behavior:

- one optional no-header covariate file
- columns: `FAMID`, `INDID`, then quantitative covariates

## GCTA

Current GCTA phenotype export behavior:

- one no-header multi-trait phenotype file
- columns: `FID`, `IID`, then the selected trait columns in CLI order
- missing phenotype values default to `NA`
- `--gcta-missing-token -9` switches GCTA phenotype missing values to `-9`

Current GCTA covariate export behavior:

- `qcovar.tsv` for quantitative covariates
- `covar.tsv` for discrete covariates
- both files are no-header and start with `FID`, `IID`

`manifest.json` records a 1-based `trait_column_indices` mapping that matches
the phenotype-column order used for GCTA `--mpheno`.

## GEMMA

Current GEMMA phenotype export behavior:

- one no-header BIMBAM-style phenotype file
- one column per selected trait in CLI order
- no sample ID, FID, or IID columns in the phenotype file
- missing phenotype values are written as `NA`

Rows follow the shared genotype-order alignment rules. When
`--gwas-genotype-order` points to a `.fam` or `.tfam` file and
`--gwas-iid-column` is provided, rows are matched by IID while exported
phenotype values still come from the matched phenotype table row.

Use `gemma/phenotypes.tsv` with GEMMA `-p`. GEMMA `-n` selects the 1-based
phenotype column recorded in `manifest.json` as `trait_column_indices`.

## rMVP

Current rMVP phenotype export behavior:

- one wide TSV with a header
- first column: `taxa`
- remaining columns: selected traits in CLI order
- missing phenotype values are written as `NA`

Current rMVP covariate export behavior:

- one wide TSV with a header
- first column: `taxa`
- remaining columns: selected quantitative covariates in CLI order

rMVP covariates are order-sensitive. When an order file is provided, use the
generated `sample_audit.tsv` and `manifest.json` to confirm that phenotype and
covariate rows follow the intended genotype/sample order.

## Manifest Fields

The current `manifest.json` records:

- selected formats
- selected traits
- selected covariates
- sample ID / FID / IID columns and defaulting behavior
- genotype-order file path, when used
- included samples
- dropped samples
- mismatch sets between phenotype and genotype order
- missing values per trait
- output file paths and row counts
- QC status from the parent QC run

## Filename Sanitization

Per-trait filenames are sanitized to lowercase filesystem-friendly names.

Current rules:

- non-alphanumeric separators are replaced with `_`
- repeated `_` characters are collapsed
- leading and trailing punctuation is trimmed
- filename collisions are resolved deterministically with suffixes such as `__2`
