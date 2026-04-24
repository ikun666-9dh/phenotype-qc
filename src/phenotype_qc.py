from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path

import pandas as pd
from phenotype_qc_gwas_export import GwasExportConfig, prepare_gwas_exports
from phenotype_qc_version import __version__ as TOOL_VERSION


__version__ = TOOL_VERSION
SUMMARY_SCHEMA_VERSION = "1"


BATCH_SUMMARY_COLUMNS = [
    "source_file",
    "status",
    "has_qc_issues",
    "row_count",
    "missing_required_columns",
    "missing_values",
    "duplicate_sample_ids",
    "duplicate_column_values",
    "out_of_range_values",
    "non_numeric_values",
    "invalid_allowed_values",
    "regex_mismatches",
    "length_violations",
    "missing_rate_threshold_violations",
    "phenotype_ids_missing_from_genotype",
    "genotype_ids_missing_from_phenotype",
]


DETAIL_FILES = {
    "missing_required_columns": {
        "filename": "missing_required_columns.tsv",
        "columns": ["source_file", "column"],
        "sort_by": ["source_file", "column"],
    },
    "missing_values": {
        "filename": "missing_values.tsv",
        "columns": ["source_file", "column", "missing_count"],
        "sort_by": ["source_file", "column"],
    },
    "duplicate_sample_ids": {
        "filename": "duplicate_sample_ids.tsv",
        "columns": ["source_file", "sample_id", "duplicate_count"],
        "sort_by": ["source_file", "sample_id"],
    },
    "duplicate_column_values": {
        "filename": "duplicate_column_values.tsv",
        "columns": ["source_file", "column", "value", "duplicate_count"],
        "sort_by": ["source_file", "column"],
    },
    "out_of_range_values": {
        "filename": "out_of_range_values.tsv",
        "columns": ["source_file", "column", "row", "value", "min", "max"],
        "sort_by": ["source_file", "column", "row"],
    },
    "non_numeric_values": {
        "filename": "non_numeric_values.tsv",
        "columns": ["source_file", "column", "row", "value"],
        "sort_by": ["source_file", "column", "row"],
    },
    "invalid_allowed_values": {
        "filename": "invalid_allowed_values.tsv",
        "columns": ["source_file", "column", "row", "value"],
        "sort_by": ["source_file", "column", "row"],
    },
    "regex_mismatches": {
        "filename": "regex_mismatches.tsv",
        "columns": ["source_file", "column", "row", "value", "regex"],
        "sort_by": ["source_file", "column", "row"],
    },
    "length_violations": {
        "filename": "length_violations.tsv",
        "columns": ["source_file", "column", "row", "value", "length", "min_length", "max_length"],
        "sort_by": ["source_file", "column", "row"],
    },
    "missing_rate_threshold_violations": {
        "filename": "missing_rate_threshold_violations.tsv",
        "columns": [
            "source_file",
            "column",
            "row_count",
            "missing_count",
            "missing_rate",
            "missing_rate_threshold",
        ],
        "sort_by": ["source_file", "column"],
    },
    "phenotype_ids_missing_from_genotype": {
        "filename": "phenotype_ids_missing_from_genotype.tsv",
        "columns": ["source_file", "sample_id"],
        "sort_by": ["source_file", "sample_id"],
    },
    "genotype_ids_missing_from_phenotype": {
        "filename": "genotype_ids_missing_from_phenotype.tsv",
        "columns": ["source_file", "sample_id"],
        "sort_by": ["source_file", "sample_id"],
    },
}

COLUMN_RULE_KEYS = {
    "required",
    "numeric",
    "allowed_values",
    "missing_rate_threshold",
    "allow_empty_string",
    "unique",
    "min",
    "max",
    "regex",
    "min_length",
    "max_length",
}

STRING_RULE_KEYS = ("regex", "min_length", "max_length")

EXIT_SUCCESS = 0
EXIT_FAILURE = 1
EXIT_QC_ISSUES = 2


def write_text_output(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate phenotype/sample tables and write report outputs."
    )
    parser.add_argument("--version", action="version", version=TOOL_VERSION)
    parser.add_argument("--input", required=True, help="Path to a CSV/TSV file or a directory.")
    parser.add_argument("--schema", help="Optional schema JSON path.")
    parser.add_argument("--sample-list", help="Optional genotype sample list path.")
    parser.add_argument(
        "--reports-root",
        help="Root directory that all generated outputs must stay under. Defaults to ./reports.",
    )
    parser.add_argument("--report-out", help="Markdown report path.")
    parser.add_argument("--summary-out", help="JSON summary path.")
    parser.add_argument("--detail-dir", help="Directory for issue detail TSV files.")
    parser.add_argument(
        "--gwas-format",
        dest="gwas_formats",
        action="append",
        help="Optional GWAS phenotype export format. Repeat for multiple formats: emmax, gcta, rmvp, gemma.",
    )
    parser.add_argument(
        "--gwas-out-dir",
        help="Optional GWAS export output directory under the active reports root.",
    )
    parser.add_argument(
        "--gwas-trait",
        dest="gwas_traits",
        action="append",
        help="Trait column to export for GWAS tools. Repeat for multiple traits.",
    )
    parser.add_argument(
        "--gwas-sample-id-column",
        help="Sample ID column to use for GWAS exports. Defaults to the schema id_column.",
    )
    parser.add_argument(
        "--gwas-fid-column",
        help="Optional family ID column for EMMAX and GCTA exports.",
    )
    parser.add_argument(
        "--gwas-iid-column",
        help="Optional individual ID column for EMMAX/GCTA exports and .fam/.tfam order matching.",
    )
    parser.add_argument(
        "--gwas-genotype-order",
        help="Optional genotype/sample order file (.fam, .tfam, or plain sample list).",
    )
    parser.add_argument(
        "--gwas-covariate",
        dest="gwas_covariates",
        action="append",
        help="Optional quantitative covariate column for GWAS exports. Repeat for multiple columns.",
    )
    parser.add_argument(
        "--gcta-covar",
        dest="gcta_covariates",
        action="append",
        help="Optional discrete GCTA covariate column. Repeat for multiple columns.",
    )
    parser.add_argument(
        "--gcta-missing-token",
        choices=["NA", "-9"],
        default="NA",
        help="Missing-value token for GCTA phenotype export. Defaults to NA.",
    )
    parser.add_argument(
        "--out",
        dest="legacy_report_out",
        help="Deprecated alias for --report-out.",
    )
    return parser.parse_args()


def detect_delimiter(path: Path) -> str:
    sample = path.read_text(encoding="utf-8-sig", errors="replace")[:4096]

    try:
        return csv.Sniffer().sniff(sample, delimiters=",\t").delimiter
    except csv.Error:
        first_line = sample.splitlines()[0] if sample else ""
        return "\t" if first_line.count("\t") >= first_line.count(",") else ","


def format_delimiter(delimiter: str) -> str:
    return "tab" if delimiter == "\t" else "comma"


def markdown_table(headers: list[str], rows: list[list[object]]) -> str:
    def clean(value: object) -> str:
        return str(value).replace("|", "\\|").replace("\n", " ")

    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    lines.extend("| " + " | ".join(clean(cell) for cell in row) + " |" for row in rows)
    return "\n".join(lines)


def normalize_allowed_value(value: object) -> str:
    text = str(value).strip()

    try:
        number = float(text)
    except ValueError:
        return text

    if number.is_integer():
        return str(int(number))

    return str(number)


def normalize_sample_ids(series: pd.Series) -> list[str]:
    sample_ids = series.dropna().map(lambda value: str(value).strip())
    return [sample_id for sample_id in sample_ids if sample_id]


def resolve_reports_root(path_text: str | None) -> Path:
    if path_text:
        return Path(path_text).resolve()
    return (Path.cwd() / "reports").resolve()


def ensure_under_reports(path: Path, reports_root: Path) -> Path:
    reports_root = reports_root.resolve()
    resolved = path.resolve()

    try:
        resolved.relative_to(reports_root)
    except ValueError as exc:
        raise ValueError(f"Output path must stay under {reports_root}: {path}") from exc

    return path


def path_relative_to_reports_root(path: Path, reports_root: Path) -> str:
    return path.resolve().relative_to(reports_root.resolve()).as_posix()


def validate_string_list(field_name: str, value: object) -> list[str]:
    if not isinstance(value, list):
        raise ValueError(f"Schema field '{field_name}' must be a list of strings.")

    for index, item in enumerate(value):
        if not isinstance(item, str):
            raise ValueError(
                f"Schema field '{field_name}' must be a list of strings. "
                f"Item {index} has type {type(item).__name__}."
            )

    return value


def validate_allowed_values(value: object) -> dict[str, list[object]]:
    if not isinstance(value, dict):
        raise ValueError(
            "Schema field 'allowed_values' must be an object mapping column names "
            "to lists of allowed values."
        )

    for column, allowed in value.items():
        if not isinstance(column, str):
            raise ValueError("Schema field 'allowed_values' keys must be strings.")
        if not isinstance(allowed, list):
            raise ValueError(
                "Schema field 'allowed_values' must be an object mapping column names "
                f"to lists of allowed values. Entry for '{column}' has type "
                f"{type(allowed).__name__}."
            )

    return value


def validate_missing_rate_threshold_value(
    field_name: str,
    column: str,
    threshold: object,
) -> float:
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
        raise ValueError(
            f"Schema field '{field_name}' values must be numbers between 0 and 1. "
            f"Invalid entry for '{column}': {threshold!r}."
        )
    if not math.isfinite(float(threshold)):
        raise ValueError(
            f"Schema field '{field_name}' values must be finite numbers between 0 and 1. "
            f"Invalid entry for '{column}': {threshold!r}."
        )
    if threshold < 0 or threshold > 1:
        raise ValueError(
            f"Schema field '{field_name}' values must be between 0 and 1. "
            f"Invalid entry for '{column}': {threshold}."
        )

    return float(threshold)


def validate_missing_rate_thresholds(value: object) -> dict[str, int | float]:
    if not isinstance(value, dict):
        raise ValueError("Schema field 'missing_rate_thresholds' must be an object.")

    for column, threshold in value.items():
        if not isinstance(column, str):
            raise ValueError("Schema field 'missing_rate_thresholds' keys must be strings.")
        validate_missing_rate_threshold_value("missing_rate_thresholds", column, threshold)

    return value


def validate_boolean_field(field_name: str, value: object) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"Schema field '{field_name}' must be a boolean.")

    return value


def validate_finite_number_field(field_name: str, value: object) -> float:
    if isinstance(value, bool):
        raise ValueError(f"Schema field '{field_name}' must be a finite number, not a boolean.")
    if not isinstance(value, (int, float)):
        raise ValueError(f"Schema field '{field_name}' must be a finite number.")

    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"Schema field '{field_name}' must be a finite number.")

    return number


def validate_regex_field(field_name: str, value: object) -> str:
    if not isinstance(value, str):
        raise ValueError(f"Schema field '{field_name}' must be a string.")

    try:
        re.compile(value)
    except re.error as exc:
        raise ValueError(
            f"Schema field '{field_name}' must be a valid regular expression."
        ) from exc

    return value


def validate_non_negative_integer_field(field_name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"Schema field '{field_name}' must be a non-negative integer.")

    return value


def validate_column_rules(value: object) -> dict[str, dict[str, object]]:
    if not isinstance(value, dict):
        raise ValueError(
            "Schema field 'column_rules' must be an object mapping column names to rule objects."
        )

    column_rules: dict[str, dict[str, object]] = {}

    for column, raw_rule in value.items():
        if not isinstance(column, str):
            raise ValueError("Schema field 'column_rules' keys must be strings.")
        if not isinstance(raw_rule, dict):
            raise ValueError(
                f"Schema field 'column_rules' entry for '{column}' must be an object."
            )

        unknown_keys = sorted(set(raw_rule) - COLUMN_RULE_KEYS)
        if unknown_keys:
            raise ValueError(
                f"Schema field 'column_rules' entry for '{column}' has unknown property "
                f"'{unknown_keys[0]}'."
            )

        rule: dict[str, object] = {}

        if "required" in raw_rule:
            rule["required"] = validate_boolean_field(
                f"column_rules.{column}.required",
                raw_rule["required"],
            )
        if "numeric" in raw_rule:
            rule["numeric"] = validate_boolean_field(
                f"column_rules.{column}.numeric",
                raw_rule["numeric"],
            )
        if "allowed_values" in raw_rule:
            allowed_values = raw_rule["allowed_values"]
            if not isinstance(allowed_values, list):
                raise ValueError(
                    f"Schema field 'column_rules.{column}.allowed_values' must be a list."
                )
            rule["allowed_values"] = allowed_values
        if "missing_rate_threshold" in raw_rule:
            rule["missing_rate_threshold"] = validate_missing_rate_threshold_value(
                f"column_rules.{column}.missing_rate_threshold",
                column,
                raw_rule["missing_rate_threshold"],
            )
        if "allow_empty_string" in raw_rule:
            rule["allow_empty_string"] = validate_boolean_field(
                f"column_rules.{column}.allow_empty_string",
                raw_rule["allow_empty_string"],
            )
        if "unique" in raw_rule:
            rule["unique"] = validate_boolean_field(
                f"column_rules.{column}.unique",
                raw_rule["unique"],
            )
        if "min" in raw_rule:
            rule["min"] = validate_finite_number_field(
                f"column_rules.{column}.min",
                raw_rule["min"],
            )
        if "max" in raw_rule:
            rule["max"] = validate_finite_number_field(
                f"column_rules.{column}.max",
                raw_rule["max"],
            )
        if "regex" in raw_rule:
            rule["regex"] = validate_regex_field(
                f"column_rules.{column}.regex",
                raw_rule["regex"],
            )
        if "min_length" in raw_rule:
            rule["min_length"] = validate_non_negative_integer_field(
                f"column_rules.{column}.min_length",
                raw_rule["min_length"],
            )
        if "max_length" in raw_rule:
            rule["max_length"] = validate_non_negative_integer_field(
                f"column_rules.{column}.max_length",
                raw_rule["max_length"],
            )
        if "min" in rule and "max" in rule and float(rule["min"]) > float(rule["max"]):
            raise ValueError(f"Schema field 'column_rules.{column}' must satisfy min <= max.")
        if (
            "min_length" in rule
            and "max_length" in rule
            and int(rule["min_length"]) > int(rule["max_length"])
        ):
            raise ValueError(
                f"Schema field 'column_rules.{column}' must satisfy min_length <= max_length."
            )

        column_rules[column] = rule

    return column_rules


def reject_non_standard_json_constant(constant: str) -> None:
    raise ValueError(f"unsupported JSON constant {constant!r}")


def build_effective_column_rules(
    columns: list[str],
    schema: dict[str, object],
) -> dict[str, dict[str, object]]:
    ordered_columns = list(
        dict.fromkeys(
            [
                *columns,
                *list(schema["required_columns"]),
                *list(schema["numeric_columns"]),
                *dict(schema["allowed_values"]).keys(),  # type: ignore[arg-type]
                *dict(schema["missing_rate_thresholds"]).keys(),  # type: ignore[arg-type]
                *dict(schema["column_rules"]).keys(),  # type: ignore[arg-type]
            ]
        )
    )
    effective_rules: dict[str, dict[str, object]] = {}
    id_column = str(schema["id_column"])
    required_columns = set(schema["required_columns"])
    numeric_columns = set(schema["numeric_columns"])
    allowed_values = dict(schema["allowed_values"])  # type: ignore[arg-type]
    missing_rate_thresholds = dict(schema["missing_rate_thresholds"])  # type: ignore[arg-type]
    raw_column_rules = dict(schema["column_rules"])  # type: ignore[arg-type]
    use_numeric_default = len(numeric_columns) == 0

    for column in ordered_columns:
        raw_rule = dict(raw_column_rules.get(column, {}))
        rule = {
            "required": column in required_columns,
            "numeric": use_numeric_default and column != id_column,
            "allowed_values": allowed_values.get(column),
            "missing_rate_threshold": missing_rate_thresholds.get(column),
            "allow_empty_string": False,
            "unique": False,
            "min": None,
            "max": None,
            "regex": None,
            "min_length": None,
            "max_length": None,
        }

        if column in numeric_columns:
            rule["numeric"] = True

        rule.update(raw_rule)

        effective_rules[column] = rule

    return effective_rules


def columns_allowing_empty_strings(schema: dict[str, object]) -> set[str]:
    raw_column_rules = dict(schema["column_rules"])  # type: ignore[arg-type]
    allowed_columns: set[str] = set()

    for column, raw_rule in raw_column_rules.items():
        rule = dict(raw_rule)
        if bool(rule.get("allow_empty_string")):
            allowed_columns.add(str(column))

    return allowed_columns


def load_schema(path_text: str | None) -> dict[str, object]:
    schema: dict[str, object] = {
        "path": None,
        "id_column": "sample_id",
        "required_columns": [],
        "numeric_columns": [],
        "allowed_values": {},
        "missing_rate_thresholds": {},
        "column_rules": {},
    }

    if not path_text:
        return schema

    path = Path(path_text)
    if not path.exists():
        raise ValueError(f"Schema file not found: {path}")
    if not path.is_file():
        raise ValueError(f"Schema path must be a file: {path}")

    try:
        raw = json.loads(
            path.read_text(encoding="utf-8-sig"),
            parse_constant=reject_non_standard_json_constant,
        )
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid schema JSON in {path}: {exc}") from exc
    except ValueError as exc:
        raise ValueError(f"Invalid schema JSON in {path}: {exc}") from exc

    if not isinstance(raw, dict):
        raise ValueError(f"Schema must be a JSON object: {path}")

    required_columns = validate_string_list(
        "required_columns",
        raw.get("required_columns", []),
    )
    numeric_columns = validate_string_list(
        "numeric_columns",
        raw.get("numeric_columns", []),
    )
    allowed_values = validate_allowed_values(raw.get("allowed_values", {}))
    missing_rate_thresholds = validate_missing_rate_thresholds(
        raw.get("missing_rate_thresholds", {})
    )
    column_rules = validate_column_rules(raw.get("column_rules", {}))

    id_column = raw.get("id_column", "sample_id")
    if not isinstance(id_column, str) or not id_column.strip():
        raise ValueError("Schema field 'id_column' must be a non-empty string.")
    schema_candidate = {
        "path": str(path),
        "id_column": id_column,
        "required_columns": required_columns,
        "numeric_columns": numeric_columns,
        "allowed_values": allowed_values,
        "missing_rate_thresholds": missing_rate_thresholds,
        "column_rules": column_rules,
    }
    effective_column_rules = build_effective_column_rules([], schema_candidate)
    id_column_rule = dict(column_rules.get(id_column, {}))
    if bool(id_column_rule.get("unique")):
        raise ValueError(
            f"Schema field 'column_rules.{id_column}.unique' is not allowed because "
            f"id_column '{id_column}' already has built-in duplicate checking."
        )
    for column, raw_rule in column_rules.items():
        effective_rule = dict(effective_column_rules[column])
        if not bool(effective_rule["numeric"]):
            continue
        for key in STRING_RULE_KEYS:
            if key in raw_rule:
                raise ValueError(
                    f"Schema field 'column_rules.{column}.{key}' is not allowed because "
                    f"column '{column}' is numeric after applying schema defaults and overrides."
                )

    schema.update(schema_candidate)
    return schema


def load_sample_list(path_text: str | None) -> tuple[str | None, set[str]]:
    if not path_text:
        return None, set()

    path = Path(path_text)
    if not path.exists():
        raise ValueError(f"Sample list file not found: {path}")
    if not path.is_file():
        raise ValueError(f"Sample list path must be a file: {path}")

    sample_ids = {
        line.strip()
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    }
    return str(path), sample_ids


def collect_input_files(input_path: Path) -> list[Path]:
    if not input_path.exists():
        raise ValueError(f"Input path not found: {input_path}")

    if input_path.is_file():
        if input_path.suffix.lower() not in {".csv", ".tsv"}:
            raise ValueError(f"Unsupported input file type: {input_path}")
        return [input_path]

    files = sorted(
        path
        for path in input_path.rglob("*")
        if path.is_file() and path.suffix.lower() in {".csv", ".tsv"}
    )

    if not files:
        raise ValueError(f"No CSV or TSV files found in directory: {input_path}")

    return files


def resolve_outputs(args: argparse.Namespace) -> tuple[Path, Path, Path, Path, Path]:
    report_text = args.report_out or args.legacy_report_out

    if args.report_out and args.legacy_report_out and args.report_out != args.legacy_report_out:
        raise ValueError("Use either --report-out or --out, not both with different values.")

    if not report_text:
        raise ValueError("Provide --report-out, or use the legacy --out alias.")

    reports_root = resolve_reports_root(args.reports_root)

    report_out = ensure_under_reports(Path(report_text), reports_root)
    summary_out = ensure_under_reports(
        Path(args.summary_out) if args.summary_out else report_out.with_suffix(".json"),
        reports_root,
    )
    column_summary_out = ensure_under_reports(
        summary_out.with_name(f"{summary_out.stem}_columns.tsv"),
        reports_root,
    )
    detail_dir = ensure_under_reports(
        Path(args.detail_dir) if args.detail_dir else report_out.parent / "issues",
        reports_root,
    )
    return report_out, summary_out, column_summary_out, detail_dir, reports_root


def gwas_export_requested(args: argparse.Namespace) -> bool:
    return bool(args.gwas_formats)


def gwas_export_options_used_without_format(args: argparse.Namespace) -> bool:
    return any(
        value
        for value in [
            args.gwas_out_dir,
            args.gwas_traits,
            args.gwas_sample_id_column,
            args.gwas_fid_column,
            args.gwas_iid_column,
            args.gwas_genotype_order,
            args.gwas_covariates,
            args.gcta_covariates,
        ]
    )


def build_gwas_export_config(
    args: argparse.Namespace,
    schema: dict[str, object],
    report_out: Path,
    reports_root: Path,
) -> GwasExportConfig | None:
    if not gwas_export_requested(args):
        if gwas_export_options_used_without_format(args):
            raise ValueError(
                "GWAS export options require at least one --gwas-format value."
            )
        return None

    output_dir = ensure_under_reports(
        Path(args.gwas_out_dir) if args.gwas_out_dir else report_out.parent / "gwas_exports",
        reports_root,
    )
    formats = list(dict.fromkeys(args.gwas_formats or []))
    return GwasExportConfig(
        formats=formats,
        output_dir=output_dir,
        trait_columns=list(args.gwas_traits or []),
        sample_id_column=str(args.gwas_sample_id_column or schema["id_column"]),
        fid_column=args.gwas_fid_column,
        iid_column=args.gwas_iid_column,
        genotype_order_path=args.gwas_genotype_order,
        quantitative_covariates=list(args.gwas_covariates or []),
        gcta_discrete_covariates=list(args.gcta_covariates or []),
        gcta_missing_token=args.gcta_missing_token,
    )


def batch_summary_output_path(summary_out: Path, reports_root: Path) -> Path:
    return ensure_under_reports(summary_out.with_name("batch_summary.tsv"), reports_root)


def source_label(path: Path, input_path: Path) -> str:
    if input_path.is_dir():
        return path.relative_to(input_path).as_posix()
    return path.name


def build_allowed_blank_masks(
    path: Path,
    delimiter: str,
    df: pd.DataFrame,
    columns: set[str],
) -> dict[str, pd.Series]:
    if not columns:
        return {}

    raw_df = pd.read_csv(
        path,
        sep=delimiter,
        usecols=sorted(columns),
        converters={column: str for column in sorted(columns)},
    )
    allowed_blank_masks: dict[str, pd.Series] = {}

    for column in sorted(columns):
        allowed_blank_mask = df[column].isna() & raw_df[column].eq("")
        if allowed_blank_mask.any():
            allowed_blank_masks[column] = allowed_blank_mask

    return allowed_blank_masks


def allowed_blank_mask_for_column(
    column: str,
    index: pd.Index,
    allowed_blank_masks: dict[str, pd.Series],
) -> pd.Series:
    return allowed_blank_masks.get(column, pd.Series(False, index=index, dtype="bool"))


def count_missing_values_by_column(
    df: pd.DataFrame,
    allowed_blank_masks: dict[str, pd.Series],
) -> dict[str, int]:
    missing_values_by_column: dict[str, int] = {}

    for column, missing_count in df.isna().sum().items():
        allowed_blank_count = 0
        if column in allowed_blank_masks:
            allowed_blank_count = int(allowed_blank_masks[column].sum())
        missing_values_by_column[column] = int(missing_count) - allowed_blank_count

    return missing_values_by_column


def duplicate_value_counts(series: pd.Series) -> list[tuple[object, int]]:
    counts: dict[object, int] = {}

    for value in series.tolist():
        counts[value] = counts.get(value, 0) + 1

    return [(value, count) for value, count in counts.items() if count > 1]


def issue_counts_have_qc_issues(issue_counts: dict[str, object]) -> bool:
    return any(int(count) > 0 for count in issue_counts.values())


def read_table(
    path: Path,
    allow_empty_string_columns: set[str] | None = None,
) -> tuple[str, pd.DataFrame, dict[str, pd.Series]]:
    delimiter = detect_delimiter(path)
    df = pd.read_csv(path, sep=delimiter)
    allowed_blank_columns = {
        column for column in set(allow_empty_string_columns or []) if column in df.columns
    }

    return (
        delimiter,
        df,
        build_allowed_blank_masks(
            path,
            delimiter,
            df,
            allowed_blank_columns,
        ),
    )


def build_column_summary(
    source_file: str,
    df: pd.DataFrame,
    column_rules: dict[str, dict[str, object]],
    missing_values_by_column: dict[str, int],
) -> list[dict[str, object]]:
    row_count = int(len(df))
    rows: list[dict[str, object]] = []

    for column in df.columns:
        rule = dict(column_rules[column])
        missing_count = missing_values_by_column[column]
        missing_rate = 0.0 if row_count == 0 else round(int(missing_count) / row_count, 6)
        threshold = rule["missing_rate_threshold"]
        rows.append(
            {
                "source_file": source_file,
                "column": column,
                "row_count": row_count,
                "missing_count": int(missing_count),
                "missing_rate": missing_rate,
                "missing_rate_threshold": "" if threshold is None else float(threshold),
                "exceeds_missing_rate_threshold": bool(
                    threshold is not None and missing_rate > float(threshold)
                ),
            }
        )

    return rows


def validate_file(
    path: Path,
    input_path: Path,
    schema: dict[str, object],
    genotype_ids: set[str],
) -> dict[str, object]:
    delimiter, df, allowed_blank_masks = read_table(
        path,
        columns_allowing_empty_strings(schema),
    )
    source_file = source_label(path, input_path)
    id_column = str(schema["id_column"])
    column_rules = build_effective_column_rules(list(df.columns), schema)
    required_columns = [
        column
        for column, rule in column_rules.items()
        if bool(rule["required"])
    ]

    details = {name: [] for name in DETAIL_FILES}
    missing_required_columns = [column for column in required_columns if column not in df.columns]

    for column in missing_required_columns:
        details["missing_required_columns"].append(
            {"source_file": source_file, "column": column}
        )

    missing_values_by_column = count_missing_values_by_column(df, allowed_blank_masks)
    for column, count in missing_values_by_column.items():
        if count:
            details["missing_values"].append(
                {"source_file": source_file, "column": column, "missing_count": int(count)}
            )

    column_summary = build_column_summary(
        source_file,
        df,
        column_rules,
        missing_values_by_column,
    )
    for row in column_summary:
        if row["exceeds_missing_rate_threshold"]:
            details["missing_rate_threshold_violations"].append(
                {
                    "source_file": row["source_file"],
                    "column": row["column"],
                    "row_count": row["row_count"],
                    "missing_count": row["missing_count"],
                    "missing_rate": row["missing_rate"],
                    "missing_rate_threshold": row["missing_rate_threshold"],
                }
            )

    phenotype_ids: set[str] = set()

    if id_column in df.columns:
        sample_ids = normalize_sample_ids(df[id_column])
        phenotype_ids = set(sample_ids)
        duplicate_counts = pd.Series(sample_ids).value_counts()
        duplicate_counts = duplicate_counts[duplicate_counts > 1].sort_index()

        for sample_id, count in duplicate_counts.items():
            details["duplicate_sample_ids"].append(
                {
                    "source_file": source_file,
                    "sample_id": sample_id,
                    "duplicate_count": int(count),
                }
            )

        if genotype_ids:
            for sample_id in sorted(phenotype_ids - genotype_ids):
                details["phenotype_ids_missing_from_genotype"].append(
                    {"source_file": source_file, "sample_id": sample_id}
                )

            for sample_id in sorted(genotype_ids - phenotype_ids):
                details["genotype_ids_missing_from_phenotype"].append(
                    {"source_file": source_file, "sample_id": sample_id}
                )

    for column, rule in column_rules.items():
        if column == id_column or column not in df.columns or not bool(rule["unique"]):
            continue

        allowed_blank_mask = allowed_blank_mask_for_column(
            column,
            df.index,
            allowed_blank_masks,
        )
        present_values = df.loc[df[column].notna() & ~allowed_blank_mask, column]

        for value, count in duplicate_value_counts(present_values):
            details["duplicate_column_values"].append(
                {
                    "source_file": source_file,
                    "column": column,
                    "value": value,
                    "duplicate_count": int(count),
                }
            )

    for column, rule in column_rules.items():
        if column not in df.columns or not bool(rule["numeric"]):
            continue

        allowed_blank_mask = allowed_blank_mask_for_column(
            column,
            df.index,
            allowed_blank_masks,
        )
        invalid_mask = (
            df[column].notna()
            & ~allowed_blank_mask
            & pd.to_numeric(df[column], errors="coerce").isna()
        )
        for index, value in df.loc[invalid_mask, column].items():
            details["non_numeric_values"].append(
                {
                    "source_file": source_file,
                    "column": column,
                    "row": int(index) + 1,
                    "value": value,
                }
            )

    for column, rule in column_rules.items():
        range_min = rule["min"]
        range_max = rule["max"]
        if (
            column not in df.columns
            or not bool(rule["numeric"])
            or (range_min is None and range_max is None)
        ):
            continue

        allowed_blank_mask = allowed_blank_mask_for_column(
            column,
            df.index,
            allowed_blank_masks,
        )
        numeric_values = pd.to_numeric(df[column], errors="coerce")
        present_numeric_mask = (
            df[column].notna()
            & ~allowed_blank_mask
            & numeric_values.notna()
        )
        out_of_range_mask = pd.Series(False, index=df.index, dtype="bool")

        if range_min is not None:
            out_of_range_mask |= present_numeric_mask & (numeric_values < float(range_min))
        if range_max is not None:
            out_of_range_mask |= present_numeric_mask & (numeric_values > float(range_max))

        for index, value in df.loc[out_of_range_mask, column].items():
            details["out_of_range_values"].append(
                {
                    "source_file": source_file,
                    "column": column,
                    "row": int(index) + 1,
                    "value": value,
                    "min": "" if range_min is None else float(range_min),
                    "max": "" if range_max is None else float(range_max),
                }
            )

    for column, rule in column_rules.items():
        raw_values = rule["allowed_values"]
        if column not in df.columns or raw_values is None:
            continue

        allowed = {normalize_allowed_value(value) for value in raw_values}
        allowed_blank_mask = allowed_blank_mask_for_column(
            column,
            df.index,
            allowed_blank_masks,
        )
        invalid_mask = (
            df[column].notna()
            & ~allowed_blank_mask
            & ~df[column].map(normalize_allowed_value).isin(allowed)
        )

        for index, value in df.loc[invalid_mask, column].items():
            details["invalid_allowed_values"].append(
                {
                    "source_file": source_file,
                    "column": column,
                    "row": int(index) + 1,
                    "value": value,
                }
            )

    for column, rule in column_rules.items():
        pattern = rule["regex"]
        if column not in df.columns or bool(rule["numeric"]) or pattern is None:
            continue

        compiled_pattern = re.compile(str(pattern))
        allowed_blank_mask = allowed_blank_mask_for_column(
            column,
            df.index,
            allowed_blank_masks,
        )
        present_values = df.loc[df[column].notna() & ~allowed_blank_mask, column]
        mismatch_mask = present_values.map(
            lambda value: compiled_pattern.fullmatch(str(value)) is None
        )

        for index, value in present_values[mismatch_mask].items():
            details["regex_mismatches"].append(
                {
                    "source_file": source_file,
                    "column": column,
                    "row": int(index) + 1,
                    "value": value,
                    "regex": str(pattern),
                }
            )

    for column, rule in column_rules.items():
        min_length = rule["min_length"]
        max_length = rule["max_length"]
        if (
            column not in df.columns
            or bool(rule["numeric"])
            or (min_length is None and max_length is None)
        ):
            continue

        allowed_blank_mask = allowed_blank_mask_for_column(
            column,
            df.index,
            allowed_blank_masks,
        )
        present_values = df.loc[df[column].notna() & ~allowed_blank_mask, column]
        value_lengths = present_values.map(lambda value: len(str(value)))
        violation_mask = pd.Series(False, index=present_values.index, dtype="bool")

        if min_length is not None:
            violation_mask |= value_lengths < int(min_length)
        if max_length is not None:
            violation_mask |= value_lengths > int(max_length)

        for index, value in present_values[violation_mask].items():
            details["length_violations"].append(
                {
                    "source_file": source_file,
                    "column": column,
                    "row": int(index) + 1,
                    "value": value,
                    "length": int(value_lengths.loc[index]),
                    "min_length": "" if min_length is None else int(min_length),
                    "max_length": "" if max_length is None else int(max_length),
                }
            )

    issue_counts = {
        "missing_required_columns": len(details["missing_required_columns"]),
        "missing_values": sum(missing_values_by_column.values()),
        "duplicate_sample_ids": sum(
            row["duplicate_count"] for row in details["duplicate_sample_ids"]
        ),
        "duplicate_column_values": sum(
            row["duplicate_count"] for row in details["duplicate_column_values"]
        ),
        "non_numeric_values": len(details["non_numeric_values"]),
        "out_of_range_values": len(details["out_of_range_values"]),
        "invalid_allowed_values": len(details["invalid_allowed_values"]),
        "regex_mismatches": len(details["regex_mismatches"]),
        "length_violations": len(details["length_violations"]),
        "missing_rate_threshold_violations": len(details["missing_rate_threshold_violations"]),
        "phenotype_ids_missing_from_genotype": len(
            details["phenotype_ids_missing_from_genotype"]
        ),
        "genotype_ids_missing_from_phenotype": len(
            details["genotype_ids_missing_from_phenotype"]
        ),
    }

    return {
        "source_file": source_file,
        "delimiter": format_delimiter(delimiter),
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "missing_required_columns": missing_required_columns,
        "missing_values_by_column": missing_values_by_column,
        "column_summary": column_summary,
        "issue_counts": issue_counts,
        "details": details,
    }


def build_summary(
    input_path: Path,
    schema_path: str | None,
    sample_list_path: str | None,
    results: list[dict[str, object]],
) -> tuple[
    dict[str, object],
    dict[str, list[dict[str, object]]],
    list[dict[str, object]],
]:
    detail_rows = {name: [] for name in DETAIL_FILES}
    column_summary_rows: list[dict[str, object]] = []
    total_issue_counts = {name: 0 for name in DETAIL_FILES}

    for result in results:
        column_summary_rows.extend(list(result["column_summary"]))
        for name in DETAIL_FILES:
            rows = list(result["details"][name])
            detail_rows[name].extend(rows)
            if name in {"duplicate_sample_ids", "duplicate_column_values"}:
                total_issue_counts[name] += sum(row["duplicate_count"] for row in rows)
            elif name == "missing_values":
                total_issue_counts[name] += sum(row["missing_count"] for row in rows)
            else:
                total_issue_counts[name] += len(rows)

    file_summaries = []
    for result in results:
        issue_counts = dict(result["issue_counts"])  # type: ignore[arg-type]
        file_has_qc_issues = issue_counts_have_qc_issues(issue_counts)
        file_summaries.append(
            {
                "source_file": result["source_file"],
                "delimiter": result["delimiter"],
                "row_count": result["row_count"],
                "column_count": result["column_count"],
                "status": "qc_issues" if file_has_qc_issues else "clean",
                "has_qc_issues": file_has_qc_issues,
                "missing_required_columns": result["missing_required_columns"],
                "missing_values_by_column": result["missing_values_by_column"],
                "column_summary": [
                    {
                        **row,
                        "missing_rate_threshold": (
                            None
                            if row["missing_rate_threshold"] == ""
                            else row["missing_rate_threshold"]
                        ),
                    }
                    for row in result["column_summary"]
                ],
                "issue_counts": issue_counts,
            }
        )

    files_processed = len(results)
    files_with_qc_issues = sum(
        1 for file_summary in file_summaries if bool(file_summary["has_qc_issues"])
    )
    files_clean = files_processed - files_with_qc_issues
    has_qc_issues = files_with_qc_issues > 0
    summary = {
        "tool_version": TOOL_VERSION,
        "summary_schema_version": SUMMARY_SCHEMA_VERSION,
        "input": str(input_path),
        "schema": schema_path,
        "sample_list": sample_list_path,
        "status": "qc_issues" if has_qc_issues else "clean",
        "has_qc_issues": has_qc_issues,
        "files_processed": files_processed,
        "files_clean": files_clean,
        "files_with_qc_issues": files_with_qc_issues,
        "totals": {
            "row_count": sum(int(result["row_count"]) for result in results),
            "issue_counts": total_issue_counts,
        },
        "files": file_summaries,
    }
    return summary, detail_rows, column_summary_rows


def build_report(
    input_path: Path,
    schema_path: str | None,
    sample_list_path: str | None,
    results: list[dict[str, object]],
    summary: dict[str, object],
    detail_dir: Path,
) -> str:
    total_issue_counts = summary["totals"]["issue_counts"]
    issue_rows = [
        ["Missing required columns", total_issue_counts["missing_required_columns"]],
        ["Missing values", total_issue_counts["missing_values"]],
        ["Duplicate sample IDs", total_issue_counts["duplicate_sample_ids"]],
        ["Duplicate column values", total_issue_counts["duplicate_column_values"]],
        ["Non-numeric values", total_issue_counts["non_numeric_values"]],
        ["Out-of-range values", total_issue_counts["out_of_range_values"]],
        ["Invalid allowed values", total_issue_counts["invalid_allowed_values"]],
        ["Regex mismatches", total_issue_counts["regex_mismatches"]],
        ["Length violations", total_issue_counts["length_violations"]],
        [
            "Missing-rate threshold violations",
            total_issue_counts["missing_rate_threshold_violations"],
        ],
        [
            "Phenotype IDs missing from genotype list",
            total_issue_counts["phenotype_ids_missing_from_genotype"],
        ],
        [
            "Genotype IDs missing from phenotype file",
            total_issue_counts["genotype_ids_missing_from_phenotype"],
        ],
    ]

    lines = [
        "# Phenotype QC Report",
        "",
        f"- Input path: `{input_path}`",
        f"- Files processed: `{summary['files_processed']}`",
        f"- Schema: `{schema_path or 'none'}`",
        f"- Sample list: `{sample_list_path or 'none'}`",
        f"- Summary JSON: `{summary.get('summary_path', '')}`",
        f"- Column summary TSV: `{summary.get('column_summary_path', '')}`",
        f"- Detail directory: `{detail_dir}`",
        "",
        "## Overall Issue Summary",
        "",
        markdown_table(["Issue", "Count"], issue_rows),
        "",
        "## Files",
        "",
    ]

    for result in results:
        issue_counts = result["issue_counts"]
        lines.extend(
            [
                f"### `{result['source_file']}`",
                "",
                f"- Delimiter: `{result['delimiter']}`",
                f"- Row count: `{result['row_count']}`",
                f"- Column count: `{result['column_count']}`",
                "",
                "#### Issue Counts",
                "",
                markdown_table(
                    ["Issue", "Count"],
                    [
                        ["Missing required columns", issue_counts["missing_required_columns"]],
                        ["Missing values", issue_counts["missing_values"]],
                        ["Duplicate sample IDs", issue_counts["duplicate_sample_ids"]],
                        ["Duplicate column values", issue_counts["duplicate_column_values"]],
                        ["Non-numeric values", issue_counts["non_numeric_values"]],
                        ["Out-of-range values", issue_counts["out_of_range_values"]],
                        ["Invalid allowed values", issue_counts["invalid_allowed_values"]],
                        ["Regex mismatches", issue_counts["regex_mismatches"]],
                        ["Length violations", issue_counts["length_violations"]],
                        [
                            "Missing-rate threshold violations",
                            issue_counts["missing_rate_threshold_violations"],
                        ],
                        [
                            "Phenotype IDs missing from genotype list",
                            issue_counts["phenotype_ids_missing_from_genotype"],
                        ],
                        [
                            "Genotype IDs missing from phenotype file",
                            issue_counts["genotype_ids_missing_from_phenotype"],
                        ],
                    ],
                ),
                "",
            ]
        )

        if result["missing_required_columns"]:
            lines.append(
                "- Missing required columns: "
                + ", ".join(f"`{column}`" for column in result["missing_required_columns"])
            )
            lines.append("")

        if result["details"]["missing_rate_threshold_violations"]:
            lines.append(
                "- Missing-rate threshold violations: "
                + ", ".join(
                    f"`{row['column']}` ({row['missing_rate']:.3f} > {row['missing_rate_threshold']:.3f})"
                    for row in result["details"]["missing_rate_threshold_violations"]
                )
            )
            lines.append("")

        lines.extend(
            [
                "#### Missingness by Column",
                "",
                markdown_table(
                    [
                        "Column",
                        "Missing values",
                        "Missing rate",
                        "Threshold",
                        "Exceeds threshold",
                    ],
                    [
                        [
                            row["column"],
                            row["missing_count"],
                            f"{row['missing_rate']:.3f}",
                            (
                                ""
                                if row["missing_rate_threshold"] == ""
                                else f"{float(row['missing_rate_threshold']):.3f}"
                            ),
                            "yes" if row["exceeds_missing_rate_threshold"] else "no",
                        ]
                        for row in result["column_summary"]
                    ],
                ),
                "",
            ]
        )

    return "\n".join(lines)


def write_summary_json(path: Path, summary: dict[str, object]) -> None:
    write_text_output(path, json.dumps(summary, indent=2))


def write_detail_tables(detail_dir: Path, detail_rows: dict[str, list[dict[str, object]]]) -> None:
    detail_dir.mkdir(parents=True, exist_ok=True)

    for name, spec in DETAIL_FILES.items():
        table = pd.DataFrame(detail_rows[name], columns=spec["columns"])
        if not table.empty:
            table = table.sort_values(by=spec["sort_by"], kind="mergesort").reset_index(
                drop=True
            )
        table.to_csv(
            detail_dir / spec["filename"],
            sep="\t",
            index=False,
            encoding="utf-8",
            lineterminator="\n",
        )


def write_column_summary(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = [
        "source_file",
        "column",
        "row_count",
        "missing_count",
        "missing_rate",
        "missing_rate_threshold",
        "exceeds_missing_rate_threshold",
    ]
    table = pd.DataFrame(rows, columns=columns)
    table.to_csv(path, sep="\t", index=False, encoding="utf-8", lineterminator="\n")


def write_batch_summary(path: Path, summary: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    file_summaries = list(summary.get("files", []))  # type: ignore[arg-type]
    for file_summary in file_summaries:
        issue_counts = dict(file_summary["issue_counts"])
        rows.append(
            {
                "source_file": file_summary["source_file"],
                "status": file_summary["status"],
                "has_qc_issues": file_summary["has_qc_issues"],
                "row_count": file_summary["row_count"],
                "missing_required_columns": issue_counts["missing_required_columns"],
                "missing_values": issue_counts["missing_values"],
                "duplicate_sample_ids": issue_counts["duplicate_sample_ids"],
                "duplicate_column_values": issue_counts["duplicate_column_values"],
                "out_of_range_values": issue_counts["out_of_range_values"],
                "non_numeric_values": issue_counts["non_numeric_values"],
                "invalid_allowed_values": issue_counts["invalid_allowed_values"],
                "regex_mismatches": issue_counts["regex_mismatches"],
                "length_violations": issue_counts["length_violations"],
                "missing_rate_threshold_violations": issue_counts[
                    "missing_rate_threshold_violations"
                ],
                "phenotype_ids_missing_from_genotype": issue_counts[
                    "phenotype_ids_missing_from_genotype"
                ],
                "genotype_ids_missing_from_phenotype": issue_counts[
                    "genotype_ids_missing_from_phenotype"
                ],
            }
        )

    table = pd.DataFrame(rows, columns=BATCH_SUMMARY_COLUMNS)
    table.to_csv(path, sep="\t", index=False, encoding="utf-8", lineterminator="\n")


def summary_has_qc_issues(summary: dict[str, object]) -> bool:
    if "has_qc_issues" in summary:
        return bool(summary["has_qc_issues"])
    file_summaries = list(summary.get("files", []))  # type: ignore[arg-type]
    return any(
        bool(file_summary["has_qc_issues"])
        if "has_qc_issues" in file_summary
        else issue_counts_have_qc_issues(dict(file_summary["issue_counts"]))
        for file_summary in file_summaries
    )


def main() -> int:
    try:
        args = parse_args()
    except SystemExit as exc:
        if exc.code == 0:
            return EXIT_SUCCESS
        return EXIT_FAILURE

    input_path = Path(args.input)

    try:
        schema = load_schema(args.schema)
        report_out, summary_out, column_summary_out, detail_dir, reports_root = resolve_outputs(
            args
        )
        gwas_export_config = build_gwas_export_config(args, schema, report_out, reports_root)
        sample_list_path, genotype_ids = load_sample_list(args.sample_list)
        input_files = collect_input_files(input_path)
        results = [
            validate_file(path, input_path, schema, genotype_ids)
            for path in input_files
        ]
        summary, detail_rows, column_summary_rows = build_summary(
            input_path,
            schema["path"],
            sample_list_path,
            results,
        )
        batch_summary_out = (
            batch_summary_output_path(summary_out, reports_root) if input_path.is_dir() else None
        )
        summary["summary_path"] = path_relative_to_reports_root(summary_out, reports_root)
        summary["column_summary_path"] = path_relative_to_reports_root(
            column_summary_out,
            reports_root,
        )
        gwas_exports = None
        if gwas_export_config is not None:
            if input_path.is_dir():
                raise ValueError(
                    "GWAS phenotype export currently supports only single-file --input values."
                )
            _, export_df, export_allowed_blank_masks = read_table(
                input_path,
                columns_allowing_empty_strings(schema),
            )
            gwas_exports = prepare_gwas_exports(
                df=export_df,
                allowed_blank_masks=export_allowed_blank_masks,
                input_path=input_path,
                schema_path=summary["schema"],
                reports_root=reports_root,
                summary=summary,
                config=gwas_export_config,
            )
        report = build_report(
            input_path,
            summary["schema"],
            summary["sample_list"],
            results,
            summary,
            detail_dir,
        )

        write_text_output(report_out, report)
        write_summary_json(summary_out, summary)
        write_column_summary(column_summary_out, column_summary_rows)
        if batch_summary_out is not None:
            write_batch_summary(batch_summary_out, summary)
        write_detail_tables(detail_dir, detail_rows)
        if gwas_exports is not None:
            for export_file in gwas_exports.files:
                write_text_output(export_file.path, export_file.content)
            for warning_text in gwas_exports.warnings:
                print(f"Warning: {warning_text}", file=sys.stderr)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return EXIT_FAILURE

    print(f"Wrote report to {report_out}")
    print(f"Wrote summary to {summary_out}")
    print(f"Wrote column summary to {column_summary_out}")
    print(f"Wrote detail files to {detail_dir}")
    if gwas_export_config is not None:
        print(f"Wrote GWAS exports to {gwas_export_config.output_dir}")
    if summary_has_qc_issues(summary):
        return EXIT_QC_ISSUES
    return EXIT_SUCCESS


if __name__ == "__main__":
    raise SystemExit(main())
