from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd


SUPPORTED_GWAS_FORMATS = ("emmax", "gcta", "rmvp", "gemma")


@dataclass(frozen=True)
class GwasExportConfig:
    formats: list[str]
    output_dir: Path
    trait_columns: list[str]
    sample_id_column: str
    fid_column: str | None
    iid_column: str | None
    genotype_order_path: str | None
    quantitative_covariates: list[str]
    gcta_discrete_covariates: list[str]
    gcta_missing_token: str


@dataclass(frozen=True)
class PreparedExportFile:
    path: Path
    content: str
    format_name: str
    file_kind: str
    row_count: int
    trait: str | None = None


@dataclass(frozen=True)
class PreparedGwasExports:
    files: list[PreparedExportFile]
    warnings: list[str]
    manifest: dict[str, object]


@dataclass(frozen=True)
class OrderEntry:
    sample_id: str
    fid: str
    iid: str
    order_match_key: str
    line_number: int


@dataclass(frozen=True)
class ExportRow:
    sample_id: str
    fid: str
    iid: str
    order_match_key: str
    trait_values: dict[str, str | None]
    quantitative_covariates: dict[str, str | None]
    discrete_covariates: dict[str, str | None]
    source: str


def prepare_gwas_exports(
    df: pd.DataFrame,
    allowed_blank_masks: dict[str, pd.Series],
    input_path: Path,
    schema_path: str | None,
    reports_root: Path,
    summary: dict[str, object],
    config: GwasExportConfig,
) -> PreparedGwasExports:
    validate_export_config(config)
    validate_selected_columns(df, config)
    order_entries = load_order_entries(config.genotype_order_path)
    phenotype_rows = build_phenotype_rows(df, allowed_blank_masks, config)
    included_rows, audit_rows, phenotype_not_in_order, order_not_in_phenotype = align_rows(
        phenotype_rows,
        order_entries,
        config,
    )
    trait_filenames = build_trait_filenames(config.trait_columns)
    warnings = []
    missing_values_by_trait: dict[str, int] = {}
    entirely_missing_traits: list[str] = []
    for trait in config.trait_columns:
        missing_count = sum(1 for row in included_rows if row.trait_values[trait] is None)
        missing_values_by_trait[trait] = missing_count
        if missing_count == len(included_rows):
            entirely_missing_traits.append(trait)
            warnings.append(
                f"Selected GWAS trait '{trait}' is entirely missing after export filtering."
            )

    files: list[PreparedExportFile] = []
    files.extend(
        build_emmax_files(
            included_rows,
            config,
            trait_filenames,
        )
    )
    files.extend(
        build_gcta_files(
            included_rows,
            config,
        )
    )
    files.extend(
        build_rmvp_files(
            included_rows,
            config,
        )
    )
    files.extend(
        build_gemma_files(
            included_rows,
            config,
        )
    )

    sample_audit_path = config.output_dir / "sample_audit.tsv"
    sample_audit_content = build_sample_audit(audit_rows)
    files.append(
        PreparedExportFile(
            path=sample_audit_path,
            content=sample_audit_content,
            format_name="shared",
            file_kind="sample_audit",
            row_count=len(audit_rows),
        )
    )

    manifest = build_manifest(
        input_path=input_path,
        schema_path=schema_path,
        reports_root=reports_root,
        summary=summary,
        config=config,
        files=files,
        included_rows=included_rows,
        phenotype_not_in_order=phenotype_not_in_order,
        order_not_in_phenotype=order_not_in_phenotype,
        missing_values_by_trait=missing_values_by_trait,
        entirely_missing_traits=entirely_missing_traits,
        trait_filenames=trait_filenames,
        warnings=warnings,
    )
    manifest_path = config.output_dir / "manifest.json"
    files.append(
        PreparedExportFile(
            path=manifest_path,
            content=json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            format_name="shared",
            file_kind="manifest",
            row_count=0,
        )
    )
    return PreparedGwasExports(files=files, warnings=warnings, manifest=manifest)


def validate_export_config(config: GwasExportConfig) -> None:
    if not config.formats:
        raise ValueError("Provide at least one --gwas-format to enable GWAS exports.")
    unknown_formats = sorted(set(config.formats) - set(SUPPORTED_GWAS_FORMATS))
    if unknown_formats:
        raise ValueError(f"Unsupported --gwas-format value: {unknown_formats[0]}")
    if not config.trait_columns:
        raise ValueError("Provide at least one --gwas-trait when GWAS export is enabled.")
    if config.gcta_missing_token not in {"NA", "-9"}:
        raise ValueError("--gcta-missing-token must be one of: NA, -9.")
    if config.gcta_discrete_covariates and "gcta" not in config.formats:
        raise ValueError("--gcta-covar can only be used when --gwas-format gcta is selected.")


def validate_selected_columns(
    df: pd.DataFrame,
    config: GwasExportConfig,
) -> set[str]:
    selected_columns = {
        config.sample_id_column,
        *config.trait_columns,
        *config.quantitative_covariates,
        *config.gcta_discrete_covariates,
    }
    if config.fid_column:
        selected_columns.add(config.fid_column)
    if config.iid_column:
        selected_columns.add(config.iid_column)
    missing_columns = [column for column in selected_columns if column not in df.columns]
    if missing_columns:
        raise ValueError(
            f"Selected GWAS export column not found in input table: {missing_columns[0]}"
        )
    duplicates = duplicate_cli_values(
        [
            *config.trait_columns,
            *config.quantitative_covariates,
            *config.gcta_discrete_covariates,
        ]
    )
    if duplicates:
        raise ValueError(f"Duplicate GWAS export column was requested more than once: {duplicates[0]}")
    return selected_columns


def duplicate_cli_values(values: list[str]) -> list[str]:
    seen: set[str] = set()
    duplicates: list[str] = []
    for value in values:
        if value in seen and value not in duplicates:
            duplicates.append(value)
        seen.add(value)
    return duplicates


def load_order_entries(path_text: str | None) -> list[OrderEntry]:
    if not path_text:
        return []

    path = Path(path_text)
    if not path.exists():
        raise ValueError(f"GWAS genotype order file not found: {path}")
    if not path.is_file():
        raise ValueError(f"GWAS genotype order path must be a file: {path}")

    entries: list[OrderEntry] = []
    seen_ids: set[str] = set()
    is_fam_like = path.suffix.lower() in {".fam", ".tfam"}

    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split()
        if is_fam_like:
            if len(parts) < 2:
                raise ValueError(
                    f"GWAS genotype order file {path} must provide FID and IID on line {line_number}."
                )
            fid = parts[0].strip()
            iid = parts[1].strip()
            sample_id = iid
        else:
            sample_id = parts[0].strip()
            fid = sample_id
            iid = sample_id

        if not sample_id:
            raise ValueError(
                f"GWAS genotype order file {path} contains a blank sample ID on line {line_number}."
            )
        if sample_id in seen_ids:
            raise ValueError(
                f"GWAS genotype order file {path} contains a duplicate sample ID: {sample_id}"
            )
        seen_ids.add(sample_id)
        entries.append(
            OrderEntry(
                sample_id=sample_id,
                fid=fid or sample_id,
                iid=iid or sample_id,
                order_match_key=iid if is_fam_like else sample_id,
                line_number=line_number,
            )
        )

    return entries


def build_phenotype_rows(
    df: pd.DataFrame,
    allowed_blank_masks: dict[str, pd.Series],
    config: GwasExportConfig,
) -> list[ExportRow]:
    sample_ids = df[config.sample_id_column]
    rows: list[ExportRow] = []
    seen_sample_ids: set[str] = set()
    seen_pairs: set[tuple[str, str]] = set()

    for index in range(len(df)):
        sample_id = normalized_identifier(sample_ids.iloc[index])
        if sample_id is None:
            raise ValueError(
                f"Missing sample ID is not allowed for GWAS export in column '{config.sample_id_column}' at row {index + 1}."
            )
        if sample_id in seen_sample_ids:
            raise ValueError(
                f"Duplicate sample IDs are not allowed for GWAS export: {sample_id}"
            )
        seen_sample_ids.add(sample_id)

        fid = sample_id if config.fid_column is None else normalized_identifier(
            df[config.fid_column].iloc[index]
        )
        iid = sample_id if config.iid_column is None else normalized_identifier(
            df[config.iid_column].iloc[index]
        )
        if fid is None:
            raise ValueError(
                f"Missing FID is not allowed for GWAS export in column '{config.fid_column}' at row {index + 1}."
            )
        if iid is None:
            raise ValueError(
                f"Missing IID is not allowed for GWAS export in column '{config.iid_column}' at row {index + 1}."
            )
        order_match_key = iid if config.iid_column is not None else sample_id

        if {"emmax", "gcta"} & set(config.formats):
            pair = (fid, iid)
            if pair in seen_pairs:
                duplicate_message = (
                    "Duplicate FID/IID pairs are not allowed for GCTA export"
                    if "gcta" in config.formats
                    else "Duplicate FAMID/INDID pairs are not allowed for EMMAX export"
                )
                raise ValueError(f"{duplicate_message}: {fid}/{iid}")
            seen_pairs.add(pair)

        trait_values = {
            trait: numeric_export_value(
                df=df,
                allowed_blank_masks=allowed_blank_masks,
                column=trait,
                row_index=index,
                context=f"GWAS trait '{trait}'",
            )
            for trait in config.trait_columns
        }
        quantitative_covariates = {
            column: numeric_export_value(
                df=df,
                allowed_blank_masks=allowed_blank_masks,
                column=column,
                row_index=index,
                context=f"GWAS covariate '{column}'",
            )
            for column in config.quantitative_covariates
        }
        discrete_covariates = {
            column: text_export_value(
                df=df,
                allowed_blank_masks=allowed_blank_masks,
                column=column,
                row_index=index,
            )
            for column in config.gcta_discrete_covariates
        }
        rows.append(
            ExportRow(
                sample_id=sample_id,
                fid=fid,
                iid=iid,
                order_match_key=order_match_key,
                trait_values=trait_values,
                quantitative_covariates=quantitative_covariates,
                discrete_covariates=discrete_covariates,
                source="phenotype",
            )
        )

    return rows

def numeric_export_value(
    df: pd.DataFrame,
    allowed_blank_masks: dict[str, pd.Series],
    column: str,
    row_index: int,
    context: str,
) -> str | None:
    mask = allowed_blank_masks.get(column)
    value = df[column].iloc[row_index]
    if pd.isna(value) or (mask is not None and bool(mask.iloc[row_index])):
        return None

    numeric_value = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    if pd.isna(numeric_value):
        raise ValueError(f"{context} contains a non-numeric value at row {row_index + 1}: {value}")

    return format_numeric_value(float(numeric_value))


def text_export_value(
    df: pd.DataFrame,
    allowed_blank_masks: dict[str, pd.Series],
    column: str,
    row_index: int,
) -> str | None:
    mask = allowed_blank_masks.get(column)
    value = df[column].iloc[row_index]
    if pd.isna(value) or (mask is not None and bool(mask.iloc[row_index])):
        return None
    return str(value)


def normalized_identifier(value: object) -> str | None:
    if pd.isna(value):
        return None
    text = str(value).strip()
    return text or None


def format_numeric_value(value: float) -> str:
    if math.isfinite(value):
        return format(value, ".15g")
    raise ValueError(f"GWAS export does not support non-finite numeric values: {value}")


def align_rows(
    phenotype_rows: list[ExportRow],
    order_entries: list[OrderEntry],
    config: GwasExportConfig,
) -> tuple[list[ExportRow], list[dict[str, object]], list[str], list[str]]:
    phenotype_by_order_match_key = {row.order_match_key: row for row in phenotype_rows}
    audit_rows: list[dict[str, object]] = []

    if not order_entries:
        included_rows = list(phenotype_rows)
        for order_index, row in enumerate(included_rows, start=1):
            audit_rows.append(
                {
                    "sample_id": row.sample_id,
                    "order_index": order_index,
                    "status": "exported",
                    "reason": "input_order",
                }
            )
        return included_rows, audit_rows, [], []

    order_match_keys = [entry.order_match_key for entry in order_entries]
    order_match_key_set = set(order_match_keys)
    phenotype_not_in_order = [
        row.sample_id for row in phenotype_rows if row.order_match_key not in order_match_key_set
    ]
    order_not_in_phenotype = [
        entry.sample_id
        for entry in order_entries
        if entry.order_match_key not in phenotype_by_order_match_key
    ]

    included_rows: list[ExportRow] = []
    for order_index, entry in enumerate(order_entries, start=1):
        matched = phenotype_by_order_match_key.get(entry.order_match_key)
        if matched is None:
            synthetic_row = ExportRow(
                sample_id=entry.sample_id,
                fid=entry.fid if config.fid_column else entry.sample_id,
                iid=entry.iid if config.iid_column else entry.sample_id,
                order_match_key=entry.order_match_key,
                trait_values={trait: None for trait in config.trait_columns},
                quantitative_covariates={column: None for column in config.quantitative_covariates},
                discrete_covariates={column: None for column in config.gcta_discrete_covariates},
                source="order_file_only",
            )
            included_rows.append(synthetic_row)
            audit_rows.append(
                {
                    "sample_id": entry.sample_id,
                    "order_index": order_index,
                    "status": "exported",
                    "reason": "missing_from_phenotype",
                }
            )
            continue

        included_rows.append(matched)
        audit_rows.append(
            {
                "sample_id": matched.sample_id,
                "order_index": order_index,
                "status": "exported",
                "reason": "matched_genotype_order",
            }
        )

    for sample_id in phenotype_not_in_order:
        audit_rows.append(
            {
                "sample_id": sample_id,
                "order_index": "",
                "status": "dropped",
                "reason": "missing_from_genotype_order",
            }
        )

    return included_rows, audit_rows, phenotype_not_in_order, order_not_in_phenotype


def build_trait_filenames(traits: list[str]) -> dict[str, str]:
    filenames: dict[str, str] = {}
    used: set[str] = set()
    for trait in traits:
        base = sanitize_filename_fragment(trait)
        candidate = base
        suffix = 2
        while candidate in used:
            candidate = f"{base}__{suffix}"
            suffix += 1
        used.add(candidate)
        filenames[trait] = candidate
    return filenames


def sanitize_filename_fragment(value: str) -> str:
    sanitized = re.sub(r"[^A-Za-z0-9._-]+", "_", value.strip().lower())
    sanitized = re.sub(r"_+", "_", sanitized).strip("._")
    return sanitized or "trait"


def build_emmax_files(
    included_rows: list[ExportRow],
    config: GwasExportConfig,
    trait_filenames: dict[str, str],
) -> list[PreparedExportFile]:
    if "emmax" not in config.formats:
        return []

    files: list[PreparedExportFile] = []
    for trait in config.trait_columns:
        lines = [
            "\t".join([row.fid, row.iid, value_for_output(row.trait_values[trait], "NA")])
            for row in included_rows
        ]
        files.append(
            PreparedExportFile(
                path=config.output_dir / "emmax" / "phenotypes" / f"{trait_filenames[trait]}.pheno.tsv",
                content="\n".join(lines) + ("\n" if lines else ""),
                format_name="emmax",
                file_kind="phenotype",
                row_count=len(included_rows),
                trait=trait,
            )
        )

    if config.quantitative_covariates:
        lines = [
            "\t".join(
                [row.fid, row.iid, *[
                    value_for_output(row.quantitative_covariates[column], "NA")
                    for column in config.quantitative_covariates
                ]]
            )
            for row in included_rows
        ]
        files.append(
            PreparedExportFile(
                path=config.output_dir / "emmax" / "covariates.tsv",
                content="\n".join(lines) + ("\n" if lines else ""),
                format_name="emmax",
                file_kind="covariates",
                row_count=len(included_rows),
            )
        )

    return files


def build_gcta_files(
    included_rows: list[ExportRow],
    config: GwasExportConfig,
) -> list[PreparedExportFile]:
    if "gcta" not in config.formats:
        return []

    files: list[PreparedExportFile] = []
    phenotype_lines = [
        "\t".join(
            [row.fid, row.iid, *[
                value_for_output(row.trait_values[trait], config.gcta_missing_token)
                for trait in config.trait_columns
            ]]
        )
        for row in included_rows
    ]
    files.append(
        PreparedExportFile(
            path=config.output_dir / "gcta" / "phenotypes.tsv",
            content="\n".join(phenotype_lines) + ("\n" if phenotype_lines else ""),
            format_name="gcta",
            file_kind="phenotype",
            row_count=len(included_rows),
        )
    )

    if config.quantitative_covariates:
        qcovar_lines = [
            "\t".join(
                [row.fid, row.iid, *[
                    value_for_output(row.quantitative_covariates[column], "NA")
                    for column in config.quantitative_covariates
                ]]
            )
            for row in included_rows
        ]
        files.append(
            PreparedExportFile(
                path=config.output_dir / "gcta" / "qcovar.tsv",
                content="\n".join(qcovar_lines) + ("\n" if qcovar_lines else ""),
                format_name="gcta",
                file_kind="qcovar",
                row_count=len(included_rows),
            )
        )

    if config.gcta_discrete_covariates:
        covar_lines = [
            "\t".join(
                [row.fid, row.iid, *[
                    value_for_output(row.discrete_covariates[column], "NA")
                    for column in config.gcta_discrete_covariates
                ]]
            )
            for row in included_rows
        ]
        files.append(
            PreparedExportFile(
                path=config.output_dir / "gcta" / "covar.tsv",
                content="\n".join(covar_lines) + ("\n" if covar_lines else ""),
                format_name="gcta",
                file_kind="covar",
                row_count=len(included_rows),
            )
        )

    return files


def build_rmvp_files(
    included_rows: list[ExportRow],
    config: GwasExportConfig,
) -> list[PreparedExportFile]:
    if "rmvp" not in config.formats:
        return []

    files: list[PreparedExportFile] = []
    phenotype_lines = [
        "\t".join(["taxa", *config.trait_columns]),
        *[
            "\t".join(
                [row.sample_id, *[
                    value_for_output(row.trait_values[trait], "NA")
                    for trait in config.trait_columns
                ]]
            )
            for row in included_rows
        ],
    ]
    files.append(
        PreparedExportFile(
            path=config.output_dir / "rmvp" / "phenotypes.tsv",
            content="\n".join(phenotype_lines) + "\n",
            format_name="rmvp",
            file_kind="phenotype",
            row_count=len(included_rows),
        )
    )

    if config.quantitative_covariates:
        covariate_lines = [
            "\t".join(["taxa", *config.quantitative_covariates]),
            *[
                "\t".join(
                    [row.sample_id, *[
                        value_for_output(row.quantitative_covariates[column], "NA")
                        for column in config.quantitative_covariates
                    ]]
                )
                for row in included_rows
            ],
        ]
        files.append(
            PreparedExportFile(
                path=config.output_dir / "rmvp" / "covariates.tsv",
                content="\n".join(covariate_lines) + "\n",
                format_name="rmvp",
                file_kind="covariates",
                row_count=len(included_rows),
            )
        )

    return files


def build_gemma_files(
    included_rows: list[ExportRow],
    config: GwasExportConfig,
) -> list[PreparedExportFile]:
    if "gemma" not in config.formats:
        return []

    phenotype_lines = [
        "\t".join(
            [
                value_for_output(row.trait_values[trait], "NA")
                for trait in config.trait_columns
            ]
        )
        for row in included_rows
    ]
    return [
        PreparedExportFile(
            path=config.output_dir / "gemma" / "phenotypes.tsv",
            content="\n".join(phenotype_lines) + ("\n" if phenotype_lines else ""),
            format_name="gemma",
            file_kind="phenotype",
            row_count=len(included_rows),
        )
    ]


def build_sample_audit(audit_rows: list[dict[str, object]]) -> str:
    lines = ["sample_id\torder_index\tstatus\treason"]
    for row in audit_rows:
        lines.append(
            "\t".join(
                [
                    str(row["sample_id"]),
                    str(row["order_index"]),
                    str(row["status"]),
                    str(row["reason"]),
                ]
            )
        )
    return "\n".join(lines) + "\n"


def build_manifest(
    input_path: Path,
    schema_path: str | None,
    reports_root: Path,
    summary: dict[str, object],
    config: GwasExportConfig,
    files: list[PreparedExportFile],
    included_rows: list[ExportRow],
    phenotype_not_in_order: list[str],
    order_not_in_phenotype: list[str],
    missing_values_by_trait: dict[str, int],
    entirely_missing_traits: list[str],
    trait_filenames: dict[str, str],
    warnings: list[str],
) -> dict[str, object]:
    output_files = [
        {
            "format": export_file.format_name,
            "kind": export_file.file_kind,
            "trait": export_file.trait,
            "path": relative_to_reports_root(export_file.path, reports_root),
            "row_count": export_file.row_count,
        }
        for export_file in files
    ]
    return {
        "input": str(input_path),
        "schema": schema_path,
        "reports_root": str(reports_root),
        "gwas_out_dir": relative_to_reports_root(config.output_dir, reports_root),
        "selected_formats": config.formats,
        "selected_traits": config.trait_columns,
        "selected_quantitative_covariates": config.quantitative_covariates,
        "selected_gcta_discrete_covariates": config.gcta_discrete_covariates,
        "sample_id_column": config.sample_id_column,
        "fid_column": config.fid_column,
        "iid_column": config.iid_column,
        "fid_behavior": "explicit_column" if config.fid_column else "default_sample_id",
        "iid_behavior": "explicit_column" if config.iid_column else "default_sample_id",
        "gcta_missing_token": config.gcta_missing_token,
        "genotype_order_file": config.genotype_order_path,
        "included_sample_count": len(included_rows),
        "included_samples": [row.sample_id for row in included_rows],
        "dropped_samples": phenotype_not_in_order,
        "dropped_sample_count": len(phenotype_not_in_order),
        "samples_in_phenotype_not_in_order": phenotype_not_in_order,
        "samples_in_order_not_in_phenotype": order_not_in_phenotype,
        "missing_values_by_trait": missing_values_by_trait,
        "entirely_missing_traits": entirely_missing_traits,
        "warnings": warnings,
        "trait_filename_map": trait_filenames,
        "trait_column_indices": {
            trait: index for index, trait in enumerate(config.trait_columns, start=1)
        },
        "qc_status": summary.get("status"),
        "qc_has_issues": summary.get("has_qc_issues"),
        "output_files": output_files,
    }


def relative_to_reports_root(path: Path, reports_root: Path) -> str:
    return path.resolve().relative_to(reports_root.resolve()).as_posix()


def value_for_output(value: str | None, missing_token: str) -> str:
    if value is None:
        return missing_token
    return value
