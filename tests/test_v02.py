from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT / "config"
FIXTURES_DIR = ROOT / "tests" / "fixtures"


EXPECTED_TOOL_VERSION = "0.1.0"
EXPECTED_SUMMARY_SCHEMA_VERSION = "1"
EXPECTED_BATCH_SUMMARY_COLUMNS = [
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
EXPECTED_SUMMARY_TOP_LEVEL_KEYS = {
    "tool_version",
    "summary_schema_version",
    "input",
    "schema",
    "sample_list",
    "status",
    "has_qc_issues",
    "files_processed",
    "files_clean",
    "files_with_qc_issues",
    "totals",
    "files",
    "summary_path",
    "column_summary_path",
}
EXPECTED_FILE_SUMMARY_KEYS = {
    "source_file",
    "delimiter",
    "row_count",
    "column_count",
    "status",
    "has_qc_issues",
    "missing_required_columns",
    "missing_values_by_column",
    "column_summary",
    "issue_counts",
}
EXPECTED_ISSUE_COUNT_KEYS = {
    "missing_required_columns",
    "missing_values",
    "duplicate_sample_ids",
    "duplicate_column_values",
    "non_numeric_values",
    "out_of_range_values",
    "invalid_allowed_values",
    "regex_mismatches",
    "length_violations",
    "missing_rate_threshold_violations",
    "phenotype_ids_missing_from_genotype",
    "genotype_ids_missing_from_phenotype",
}


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    command_args = list(args)
    if "--reports-root" not in command_args:
        output_flags = {"--out", "--report-out", "--summary-out", "--detail-dir", "--out-dir"}
        for index, arg in enumerate(args[:-1]):
            if arg not in output_flags:
                continue
            path = Path(args[index + 1])
            reports_root = path if path.name == "reports" else next(
                (parent for parent in [path, *path.parents] if parent.name == "reports"),
                None,
            )
            if reports_root is not None:
                command_args.extend(["--reports-root", str(reports_root)])
                break
    return subprocess.run(
        [sys.executable, str(ROOT / "src" / "phenotype_qc.py"), *command_args],
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
    )


def write_example_input(path: Path) -> None:
    path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t1\n",
        encoding="utf-8",
    )


def write_schema(path: Path) -> None:
    path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "required_columns": ["sample_id", "PH", "EH", "CC"],
                "numeric_columns": ["PH", "EH", "CC"],
                "allowed_values": {"CC": [0, 1, "0", "1"]},
                "missing_rate_thresholds": {"PH": 0.2},
            }
        ),
        encoding="utf-8",
    )


def build_column_rules_schema() -> dict[str, object]:
    return {
        "id_column": "sample_id",
        "column_rules": {
            "sample_id": {"required": True},
            "PH": {
                "required": True,
                "numeric": True,
                "missing_rate_threshold": 0.2,
            },
            "EH": {"numeric": True},
            "CC": {
                "numeric": True,
                "allowed_values": [0, 1, "0", "1"],
            },
        },
    }


def build_string_rules_schema() -> dict[str, object]:
    return {
        "id_column": "sample_id",
        "column_rules": {
            "sample_id": {"required": True},
            "CODE": {"numeric": False},
        },
    }


def write_column_rules_schema(path: Path) -> None:
    path.write_text(
        json.dumps(build_column_rules_schema()),
        encoding="utf-8",
    )


def write_fixture_schema(path: Path, fixture_name: str) -> None:
    path.write_text(
        (FIXTURES_DIR / fixture_name).read_text(encoding="utf-8"),
        encoding="utf-8",
    )


def assert_summary_version_metadata(summary: dict[str, object]) -> None:
    assert summary["tool_version"] == EXPECTED_TOOL_VERSION
    assert summary["summary_schema_version"] == EXPECTED_SUMMARY_SCHEMA_VERSION


def read_tsv_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)
    return fieldnames, rows


def build_expected_batch_summary_rows(
    summary: dict[str, object],
) -> list[dict[str, str]]:
    rows = []
    for file_summary in summary["files"]:
        issue_counts = file_summary["issue_counts"]
        rows.append(
            {
                "source_file": file_summary["source_file"],
                "status": file_summary["status"],
                "has_qc_issues": str(file_summary["has_qc_issues"]),
                "row_count": str(file_summary["row_count"]),
                "missing_required_columns": str(
                    issue_counts["missing_required_columns"]
                ),
                "missing_values": str(issue_counts["missing_values"]),
                "duplicate_sample_ids": str(issue_counts["duplicate_sample_ids"]),
                "duplicate_column_values": str(
                    issue_counts["duplicate_column_values"]
                ),
                "out_of_range_values": str(issue_counts["out_of_range_values"]),
                "non_numeric_values": str(issue_counts["non_numeric_values"]),
                "invalid_allowed_values": str(issue_counts["invalid_allowed_values"]),
                "regex_mismatches": str(issue_counts["regex_mismatches"]),
                "length_violations": str(issue_counts["length_violations"]),
                "missing_rate_threshold_violations": str(
                    issue_counts["missing_rate_threshold_violations"]
                ),
                "phenotype_ids_missing_from_genotype": str(
                    issue_counts["phenotype_ids_missing_from_genotype"]
                ),
                "genotype_ids_missing_from_phenotype": str(
                    issue_counts["genotype_ids_missing_from_phenotype"]
                ),
            }
        )
    return rows


def run_single_file_contract_example(tmp_path: Path) -> dict[str, object]:
    input_path = tmp_path / "contract.tsv"
    schema_path = tmp_path / "schema.json"
    sample_list_path = tmp_path / "genotype_ids.txt"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "output-contract-single"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t1\n"
        "S2\t118.3\t49.0\t0\n",
        encoding="utf-8",
    )
    write_schema(schema_path)
    sample_list_path.write_text("S1\nS2\n", encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--sample-list",
        str(sample_list_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 0, result.stderr
    return json.loads(summary_path.read_text(encoding="utf-8"))


def run_directory_contract_example(
    tmp_path: Path,
) -> tuple[dict[str, object], list[str], list[dict[str, str]]]:
    input_dir = tmp_path / "data"
    batch_dir = input_dir / "batch"
    schema_path = tmp_path / "schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "output-contract-batch"
    report_path = output_root / "batch_report.md"
    summary_path = output_root / "batch_summary.json"
    batch_summary_path = output_root / "batch_summary.tsv"
    detail_dir = output_root / "issues"

    batch_dir.mkdir(parents=True)
    (input_dir / "example.tsv").write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t1\n"
        "S2\t118.3\t49.0\t0\n",
        encoding="utf-8",
    )
    (batch_dir / "example2.tsv").write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S3\t127.8\t54.0\t0\n"
        "S6\t126.0\t53.8\t1\n",
        encoding="utf-8",
    )
    write_schema(schema_path)

    result = run_cli(
        "--input",
        str(input_dir),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 0, result.stderr
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    batch_summary_columns, batch_summary_rows = read_tsv_rows(batch_summary_path)
    return summary, batch_summary_columns, batch_summary_rows


def test_summary_json_has_required_top_level_contract_keys(tmp_path: Path) -> None:
    summary = run_single_file_contract_example(tmp_path)

    assert EXPECTED_SUMMARY_TOP_LEVEL_KEYS.issubset(summary.keys())


def test_summary_json_file_entries_have_required_contract_keys(tmp_path: Path) -> None:
    summary = run_single_file_contract_example(tmp_path)

    assert len(summary["files"]) == 1
    assert EXPECTED_FILE_SUMMARY_KEYS.issubset(summary["files"][0].keys())


def test_summary_json_issue_counts_key_set_is_stable(tmp_path: Path) -> None:
    summary = run_single_file_contract_example(tmp_path)

    assert set(summary["totals"]["issue_counts"]) == EXPECTED_ISSUE_COUNT_KEYS
    assert set(summary["files"][0]["issue_counts"]) == EXPECTED_ISSUE_COUNT_KEYS


def test_batch_summary_tsv_header_order_matches_output_contract(tmp_path: Path) -> None:
    summary, batch_summary_columns, batch_summary_rows = run_directory_contract_example(
        tmp_path
    )

    assert batch_summary_columns == EXPECTED_BATCH_SUMMARY_COLUMNS
    assert batch_summary_rows == build_expected_batch_summary_rows(summary)


def test_successful_run_without_qc_issues_returns_zero(tmp_path: Path) -> None:
    input_path = tmp_path / "clean.tsv"
    schema_path = tmp_path / "schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "clean-success"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    batch_summary_path = output_root / "batch_summary.tsv"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t1\n"
        "S2\t118.3\t49.0\t0\n",
        encoding="utf-8",
    )
    write_schema(schema_path)

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 0, result.stderr
    assert report_path.exists()
    assert summary_path.exists()
    assert not batch_summary_path.exists()

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert_summary_version_metadata(summary)
    assert summary["status"] == "clean"
    assert summary["has_qc_issues"] is False
    assert summary["files_clean"] == 1
    assert summary["files_with_qc_issues"] == 0
    assert summary["files"][0]["status"] == "clean"
    assert summary["files"][0]["has_qc_issues"] is False
    assert all(count == 0 for count in summary["totals"]["issue_counts"].values())


def test_successful_run_with_qc_issues_returns_two_and_writes_outputs(tmp_path: Path) -> None:
    input_path = tmp_path / "findings.tsv"
    schema_path = tmp_path / "schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "success-with-findings"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t1\n"
        "S2\t\t49.0\t0\n",
        encoding="utf-8",
    )
    write_schema(schema_path)

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr
    assert report_path.exists()
    assert summary_path.exists()
    assert (detail_dir / "missing_rate_threshold_violations.tsv").exists()

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert_summary_version_metadata(summary)
    assert summary["status"] == "qc_issues"
    assert summary["has_qc_issues"] is True
    assert summary["files_clean"] == 0
    assert summary["files_with_qc_issues"] == 1
    assert summary["files"][0]["status"] == "qc_issues"
    assert summary["files"][0]["has_qc_issues"] is True
    assert summary["totals"]["issue_counts"]["missing_values"] == 1
    assert summary["totals"]["issue_counts"]["missing_rate_threshold_violations"] == 1


def test_execution_failure_returns_one(tmp_path: Path) -> None:
    input_path = tmp_path / "missing.tsv"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "execution-failure" / "report.md"

    result = run_cli(
        "--input",
        str(input_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Input path not found" in result.stderr
    assert not report_path.exists()


def test_legacy_schema_fields_still_work_without_column_rules(tmp_path: Path) -> None:
    input_path = tmp_path / "legacy.tsv"
    schema_path = tmp_path / "legacy_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "legacy-schema"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t1\n"
        "S2\t\t48.8\t0\n",
        encoding="utf-8",
    )
    write_schema(schema_path)

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    ph_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "PH"
    )

    assert file_summary["issue_counts"]["missing_rate_threshold_violations"] == 1
    assert ph_summary["missing_count"] == 1
    assert ph_summary["missing_rate_threshold"] == 0.2
    assert (detail_dir / "missing_rate_threshold_violations.tsv").exists()


def test_column_rules_schema_works(tmp_path: Path) -> None:
    input_path = tmp_path / "column_rules.tsv"
    schema_path = tmp_path / "column_rules.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "column-rules"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t1\n"
        "S2\t\tbad\t2\n"
        "S3\t118.1\t48.8\t0\n",
        encoding="utf-8",
    )
    write_column_rules_schema(schema_path)

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    ph_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "PH"
    )

    assert file_summary["issue_counts"]["non_numeric_values"] == 1
    assert file_summary["issue_counts"]["invalid_allowed_values"] == 1
    assert file_summary["issue_counts"]["missing_rate_threshold_violations"] == 1
    assert ph_summary["missing_count"] == 1
    assert ph_summary["exceeds_missing_rate_threshold"] is True


def test_unique_column_rule_clean_non_id_column_returns_zero(tmp_path: Path) -> None:
    input_path = tmp_path / "unique_clean.tsv"
    schema_path = tmp_path / "unique_clean_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "unique-clean"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t1\n"
        "S2\t118.3\t49.0\t0\n"
        "S3\t117.1\t48.8\t1\n",
        encoding="utf-8",
    )
    schema = build_column_rules_schema()
    schema["column_rules"]["PH"]["unique"] = True  # type: ignore[index]
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 0, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    duplicate_column_values = (
        detail_dir / "duplicate_column_values.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()

    assert file_summary["issue_counts"]["duplicate_column_values"] == 0
    assert summary["totals"]["issue_counts"]["duplicate_column_values"] == 0
    assert len(duplicate_column_values) == 1


def test_unique_column_rule_reports_duplicate_values_and_returns_two(tmp_path: Path) -> None:
    input_path = tmp_path / "unique_findings.tsv"
    schema_path = tmp_path / "unique_findings_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "unique-findings"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t1\n"
        "S2\t120.5\t49.0\t0\n"
        "S3\t118.1\t48.8\t1\n",
        encoding="utf-8",
    )
    schema = build_column_rules_schema()
    schema["column_rules"]["PH"]["unique"] = True  # type: ignore[index]
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    duplicate_column_values = (
        detail_dir / "duplicate_column_values.tsv"
    ).read_text(encoding="utf-8")

    assert file_summary["issue_counts"]["duplicate_column_values"] == 2
    assert summary["totals"]["issue_counts"]["duplicate_column_values"] == 2
    assert "PH" in duplicate_column_values
    assert "120.5" in duplicate_column_values
    assert "\t2\n" in duplicate_column_values or duplicate_column_values.endswith("\t2")


def test_min_max_column_rule_allows_values_equal_to_bounds(tmp_path: Path) -> None:
    input_path = tmp_path / "range_equal_bounds.tsv"
    schema_path = tmp_path / "range_equal_bounds_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "range-equal-bounds"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t10\t50.2\t1\n"
        "S2\t15\t49.0\t0\n"
        "S3\t20\t48.8\t1\n",
        encoding="utf-8",
    )
    schema = build_column_rules_schema()
    schema["column_rules"]["PH"]["min"] = 10  # type: ignore[index]
    schema["column_rules"]["PH"]["max"] = 20  # type: ignore[index]
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 0, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    out_of_range_values = (
        detail_dir / "out_of_range_values.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()

    assert file_summary["issue_counts"]["out_of_range_values"] == 0
    assert summary["totals"]["issue_counts"]["out_of_range_values"] == 0
    assert len(out_of_range_values) == 1


def test_min_only_column_rule_reports_values_below_bound(tmp_path: Path) -> None:
    input_path = tmp_path / "range_min_only.tsv"
    schema_path = tmp_path / "range_min_only_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "range-min-only"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t9\t50.2\t1\n"
        "S2\t10\t49.0\t0\n",
        encoding="utf-8",
    )
    schema = build_column_rules_schema()
    schema["column_rules"]["PH"]["min"] = 10  # type: ignore[index]
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    out_of_range_values = (
        detail_dir / "out_of_range_values.tsv"
    ).read_text(encoding="utf-8").splitlines()
    parts = out_of_range_values[1].split("\t")

    assert out_of_range_values[0] == "source_file\tcolumn\trow\tvalue\tmin\tmax"
    assert file_summary["issue_counts"]["out_of_range_values"] == 1
    assert summary["totals"]["issue_counts"]["out_of_range_values"] == 1
    assert parts[0] == "range_min_only.tsv"
    assert parts[1] == "PH"
    assert parts[2] == "1"
    assert parts[3].startswith("9")
    assert parts[4] == "10.0"
    assert parts[5] == ""


def test_max_only_column_rule_reports_values_above_bound(tmp_path: Path) -> None:
    input_path = tmp_path / "range_max_only.tsv"
    schema_path = tmp_path / "range_max_only_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "range-max-only"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t10\t50.2\t1\n"
        "S2\t21\t49.0\t0\n",
        encoding="utf-8",
    )
    schema = build_column_rules_schema()
    schema["column_rules"]["PH"]["max"] = 20  # type: ignore[index]
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    out_of_range_values = (
        detail_dir / "out_of_range_values.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()
    parts = out_of_range_values[1].split("\t")

    assert out_of_range_values[0] == "source_file\tcolumn\trow\tvalue\tmin\tmax"
    assert file_summary["issue_counts"]["out_of_range_values"] == 1
    assert summary["totals"]["issue_counts"]["out_of_range_values"] == 1
    assert parts[0] == "range_max_only.tsv"
    assert parts[1] == "PH"
    assert parts[2] == "2"
    assert parts[3].startswith("21")
    assert parts[4] == ""
    assert parts[5] == "20.0"


def test_out_of_range_values_ignore_missing_values(tmp_path: Path) -> None:
    input_path = tmp_path / "range_missing_values.tsv"
    schema_path = tmp_path / "range_missing_values_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "range-missing-values"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t\t50.2\t1\n"
        "S2\t12\t49.0\t0\n",
        encoding="utf-8",
    )
    schema = build_column_rules_schema()
    schema["column_rules"]["PH"]["min"] = 10  # type: ignore[index]
    schema["column_rules"]["PH"]["max"] = 20  # type: ignore[index]
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    out_of_range_values = (
        detail_dir / "out_of_range_values.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()

    assert file_summary["issue_counts"]["missing_values"] == 1
    assert file_summary["issue_counts"]["out_of_range_values"] == 0
    assert len(out_of_range_values) == 1


def test_out_of_range_values_ignore_allow_empty_string_blanks(tmp_path: Path) -> None:
    input_path = tmp_path / "range_allow_empty_string.tsv"
    schema_path = tmp_path / "range_allow_empty_string_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "range-allow-empty-string"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t\t50.2\t1\n"
        "S2\t12\t49.0\t0\n",
        encoding="utf-8",
    )
    schema = build_column_rules_schema()
    schema["column_rules"]["PH"]["allow_empty_string"] = True  # type: ignore[index]
    schema["column_rules"]["PH"]["min"] = 10  # type: ignore[index]
    schema["column_rules"]["PH"]["max"] = 20  # type: ignore[index]
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 0, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    out_of_range_values = (
        detail_dir / "out_of_range_values.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()

    assert file_summary["issue_counts"]["missing_values"] == 0
    assert file_summary["issue_counts"]["out_of_range_values"] == 0
    assert len(out_of_range_values) == 1


def test_absent_column_with_min_max_does_not_create_out_of_range_values(tmp_path: Path) -> None:
    input_path = tmp_path / "range_absent_column.tsv"
    schema_path = tmp_path / "range_absent_column_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "range-absent-column"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t12\t50.2\t1\n"
        "S2\t15\t49.0\t0\n",
        encoding="utf-8",
    )
    schema = build_column_rules_schema()
    schema["column_rules"]["ZZ"] = {  # type: ignore[index]
        "numeric": True,
        "min": 0,
        "max": 1,
    }
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 0, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    out_of_range_values = (
        detail_dir / "out_of_range_values.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()

    assert file_summary["missing_required_columns"] == []
    assert file_summary["issue_counts"]["out_of_range_values"] == 0
    assert summary["totals"]["issue_counts"]["out_of_range_values"] == 0
    assert len(out_of_range_values) == 1


def test_out_of_range_values_skip_non_numeric_present_values(tmp_path: Path) -> None:
    input_path = tmp_path / "range_non_numeric.tsv"
    schema_path = tmp_path / "range_non_numeric_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "range-non-numeric"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\tbad\t50.2\t1\n"
        "S2\t25\t49.0\t0\n",
        encoding="utf-8",
    )
    schema = build_column_rules_schema()
    schema["column_rules"]["PH"]["min"] = 10  # type: ignore[index]
    schema["column_rules"]["PH"]["max"] = 20  # type: ignore[index]
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    non_numeric_values = (
        detail_dir / "non_numeric_values.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()
    out_of_range_values = (
        detail_dir / "out_of_range_values.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()
    non_numeric_parts = non_numeric_values[1].split("\t")
    out_of_range_parts = out_of_range_values[1].split("\t")

    assert file_summary["issue_counts"]["non_numeric_values"] == 1
    assert file_summary["issue_counts"]["out_of_range_values"] == 1
    assert len(non_numeric_values) == 2
    assert len(out_of_range_values) == 2
    assert non_numeric_parts[1] == "PH"
    assert non_numeric_parts[2] == "1"
    assert non_numeric_parts[3] == "bad"
    assert out_of_range_parts[1] == "PH"
    assert out_of_range_parts[2] == "2"
    assert out_of_range_parts[3].startswith("25")


def test_allow_empty_string_true_treats_blank_as_present(tmp_path: Path) -> None:
    input_path = tmp_path / "allow_empty_string.tsv"
    schema_path = tmp_path / "allow_empty_string_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "allow-empty-string-true"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t\t50.2\t1\n"
        "S2\t118.3\t49.0\t0\n",
        encoding="utf-8",
    )
    schema = build_column_rules_schema()
    schema["column_rules"]["PH"]["allow_empty_string"] = True  # type: ignore[index]
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 0, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    ph_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "PH"
    )

    assert summary["status"] == "clean"
    assert summary["has_qc_issues"] is False
    assert file_summary["issue_counts"]["missing_values"] == 0
    assert file_summary["issue_counts"]["non_numeric_values"] == 0
    assert file_summary["issue_counts"]["invalid_allowed_values"] == 0
    assert file_summary["issue_counts"]["missing_rate_threshold_violations"] == 0
    assert ph_summary["missing_count"] == 0
    assert ph_summary["missing_rate"] == 0.0
    assert ph_summary["exceeds_missing_rate_threshold"] is False


def test_allow_empty_string_changes_only_blank_issue_from_exit_two_to_zero(
    tmp_path: Path,
) -> None:
    input_path = tmp_path / "only_blank_issue.tsv"
    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t\t50.2\t1\n"
        "S2\t118.3\t49.0\t0\n",
        encoding="utf-8",
    )

    without_allow_schema = tmp_path / "without_allow_schema.json"
    without_allow_output = tmp_path / "reports" / "pytest" / tmp_path.name / "only-blank-issue-without-allow"
    without_allow_schema.write_text(
        json.dumps(build_column_rules_schema()),
        encoding="utf-8",
    )
    without_allow_result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(without_allow_schema),
        "--report-out",
        str(without_allow_output / "report.md"),
        "--summary-out",
        str(without_allow_output / "summary.json"),
        "--detail-dir",
        str(without_allow_output / "issues"),
    )

    with_allow_schema = tmp_path / "with_allow_schema.json"
    with_allow_output = tmp_path / "reports" / "pytest" / tmp_path.name / "only-blank-issue-with-allow"
    allow_schema = build_column_rules_schema()
    allow_schema["column_rules"]["PH"]["allow_empty_string"] = True  # type: ignore[index]
    with_allow_schema.write_text(json.dumps(allow_schema), encoding="utf-8")
    with_allow_result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(with_allow_schema),
        "--report-out",
        str(with_allow_output / "report.md"),
        "--summary-out",
        str(with_allow_output / "summary.json"),
        "--detail-dir",
        str(with_allow_output / "issues"),
    )

    assert without_allow_result.returncode == 2, without_allow_result.stderr
    assert with_allow_result.returncode == 0, with_allow_result.stderr


def test_string_rules_clean_success_when_values_match_regex_and_length(
    tmp_path: Path,
) -> None:
    input_path = tmp_path / "string_rules_clean.tsv"
    schema_path = tmp_path / "string_rules_clean_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "string-rules-clean"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tCODE\n"
        "S1\tAB-123\n"
        "S2\tZX-999\n",
        encoding="utf-8",
    )
    schema = build_string_rules_schema()
    schema["column_rules"]["CODE"].update(  # type: ignore[index]
        {
            "regex": "^[A-Z]{2}-[0-9]{3}$",
            "min_length": 6,
            "max_length": 6,
        }
    )
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 0, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    regex_mismatches = (
        detail_dir / "regex_mismatches.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()
    length_violations = (
        detail_dir / "length_violations.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()

    assert summary["status"] == "clean"
    assert file_summary["issue_counts"]["regex_mismatches"] == 0
    assert file_summary["issue_counts"]["length_violations"] == 0
    assert summary["totals"]["issue_counts"]["regex_mismatches"] == 0
    assert summary["totals"]["issue_counts"]["length_violations"] == 0
    assert regex_mismatches == ["source_file\tcolumn\trow\tvalue\tregex"]
    assert length_violations == [
        "source_file\tcolumn\trow\tvalue\tlength\tmin_length\tmax_length"
    ]


def test_regex_mismatch_returns_two_and_writes_detail_rows(tmp_path: Path) -> None:
    input_path = tmp_path / "regex_mismatch.tsv"
    schema_path = tmp_path / "regex_mismatch_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "regex-mismatch"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tCODE\n"
        "S1\tAB-123\n"
        "S2\tbad123\n",
        encoding="utf-8",
    )
    schema = build_string_rules_schema()
    schema["column_rules"]["CODE"]["regex"] = "^[A-Z]{2}-[0-9]{3}$"  # type: ignore[index]
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    regex_mismatches = (
        detail_dir / "regex_mismatches.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()
    parts = regex_mismatches[1].split("\t")

    assert regex_mismatches[0] == "source_file\tcolumn\trow\tvalue\tregex"
    assert file_summary["issue_counts"]["regex_mismatches"] == 1
    assert summary["totals"]["issue_counts"]["regex_mismatches"] == 1
    assert parts[0] == "regex_mismatch.tsv"
    assert parts[1] == "CODE"
    assert parts[2] == "2"
    assert parts[3] == "bad123"
    assert parts[4] == "^[A-Z]{2}-[0-9]{3}$"


def test_min_length_violation_is_reported(tmp_path: Path) -> None:
    input_path = tmp_path / "min_length_violation.tsv"
    schema_path = tmp_path / "min_length_violation_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "min-length-violation"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tCODE\n"
        "S1\tAB\n"
        "S2\tABCD\n",
        encoding="utf-8",
    )
    schema = build_string_rules_schema()
    schema["column_rules"]["CODE"]["min_length"] = 3  # type: ignore[index]
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    length_violations = (
        detail_dir / "length_violations.tsv"
    ).read_text(encoding="utf-8").splitlines()
    parts = length_violations[1].split("\t")

    assert length_violations[0] == "source_file\tcolumn\trow\tvalue\tlength\tmin_length\tmax_length"
    assert file_summary["issue_counts"]["length_violations"] == 1
    assert summary["totals"]["issue_counts"]["length_violations"] == 1
    assert parts[0] == "min_length_violation.tsv"
    assert parts[1] == "CODE"
    assert parts[2] == "1"
    assert parts[3] == "AB"
    assert parts[4] == "2"
    assert parts[5] == "3"
    assert parts[6] == ""


def test_max_length_violation_is_reported(tmp_path: Path) -> None:
    input_path = tmp_path / "max_length_violation.tsv"
    schema_path = tmp_path / "max_length_violation_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "max-length-violation"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tCODE\n"
        "S1\tABCDE\n"
        "S2\tAB\n",
        encoding="utf-8",
    )
    schema = build_string_rules_schema()
    schema["column_rules"]["CODE"]["max_length"] = 4  # type: ignore[index]
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    length_violations = (
        detail_dir / "length_violations.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()
    parts = length_violations[1].split("\t")

    assert file_summary["issue_counts"]["length_violations"] == 1
    assert summary["totals"]["issue_counts"]["length_violations"] == 1
    assert parts[0] == "max_length_violation.tsv"
    assert parts[1] == "CODE"
    assert parts[2] == "1"
    assert parts[3] == "ABCDE"
    assert parts[4] == "5"
    assert parts[5] == ""
    assert parts[6] == "4"


def test_combined_min_and_max_length_rules_report_both_sides(tmp_path: Path) -> None:
    input_path = tmp_path / "combined_length_rules.tsv"
    schema_path = tmp_path / "combined_length_rules_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "combined-length-rules"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tCODE\n"
        "S1\tA\n"
        "S2\tABCD\n"
        "S3\tABCDEFG\n",
        encoding="utf-8",
    )
    schema = build_string_rules_schema()
    schema["column_rules"]["CODE"].update(  # type: ignore[index]
        {
            "min_length": 2,
            "max_length": 5,
        }
    )
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    length_violations = (
        detail_dir / "length_violations.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()

    assert file_summary["issue_counts"]["length_violations"] == 2
    assert summary["totals"]["issue_counts"]["length_violations"] == 2
    assert len(length_violations) == 3
    assert length_violations[1].split("\t")[3] == "A"
    assert length_violations[2].split("\t")[3] == "ABCDEFG"


def test_string_rules_allow_empty_string_true_blanks_do_not_participate(
    tmp_path: Path,
) -> None:
    input_path = tmp_path / "string_rules_allow_empty_string.tsv"
    schema_path = tmp_path / "string_rules_allow_empty_string_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "string-rules-allow-empty-string"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tCODE\n"
        "S1\t\n"
        "S2\tAB-123\n",
        encoding="utf-8",
    )
    schema = build_string_rules_schema()
    schema["column_rules"]["CODE"].update(  # type: ignore[index]
        {
            "allow_empty_string": True,
            "regex": "^[A-Z]{2}-[0-9]{3}$",
            "min_length": 6,
            "max_length": 6,
        }
    )
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 0, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    regex_mismatches = (
        detail_dir / "regex_mismatches.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()
    length_violations = (
        detail_dir / "length_violations.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()

    assert summary["status"] == "clean"
    assert file_summary["issue_counts"]["missing_values"] == 0
    assert file_summary["issue_counts"]["regex_mismatches"] == 0
    assert file_summary["issue_counts"]["length_violations"] == 0
    assert regex_mismatches == ["source_file\tcolumn\trow\tvalue\tregex"]
    assert length_violations == [
        "source_file\tcolumn\trow\tvalue\tlength\tmin_length\tmax_length"
    ]


def test_unique_column_rule_ignores_missing_values(tmp_path: Path) -> None:
    input_path = tmp_path / "unique_missing_values.tsv"
    schema_path = tmp_path / "unique_missing_values_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "unique-missing-values"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t\t1\n"
        "S2\t118.3\t\t0\n"
        "S3\t117.1\t48.8\t1\n",
        encoding="utf-8",
    )
    schema = build_column_rules_schema()
    schema["column_rules"]["EH"]["unique"] = True  # type: ignore[index]
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    duplicate_column_values = (
        detail_dir / "duplicate_column_values.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()

    assert file_summary["issue_counts"]["missing_values"] == 2
    assert file_summary["issue_counts"]["duplicate_column_values"] == 0
    assert len(duplicate_column_values) == 1


def test_allow_empty_string_absent_or_false_preserves_current_behavior(tmp_path: Path) -> None:
    input_path = tmp_path / "comparison.tsv"
    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t\t50.2\t1\n"
        "S2\t118.3\t49.0\t0\n",
        encoding="utf-8",
    )

    for label, allow_empty_string in (("absent", None), ("false", False)):
        schema_path = tmp_path / f"{label}_schema.json"
        output_root = tmp_path / "reports" / "pytest" / tmp_path.name / f"allow-empty-string-{label}"
        report_path = output_root / "report.md"
        summary_path = output_root / "summary.json"
        detail_dir = output_root / "issues"

        schema = build_column_rules_schema()
        if allow_empty_string is not None:
            schema["column_rules"]["PH"]["allow_empty_string"] = allow_empty_string  # type: ignore[index]
        schema_path.write_text(json.dumps(schema), encoding="utf-8")

        result = run_cli(
            "--input",
            str(input_path),
            "--schema",
            str(schema_path),
            "--report-out",
            str(report_path),
            "--summary-out",
            str(summary_path),
            "--detail-dir",
            str(detail_dir),
        )

        assert result.returncode == 2, f"{label}: {result.stderr}"

        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        file_summary = summary["files"][0]
        ph_summary = next(
            row for row in file_summary["column_summary"] if row["column"] == "PH"
        )

        assert summary["status"] == "qc_issues"
        assert summary["has_qc_issues"] is True
        assert file_summary["issue_counts"]["missing_values"] == 1
        assert file_summary["issue_counts"]["non_numeric_values"] == 0
        assert file_summary["issue_counts"]["invalid_allowed_values"] == 0
        assert file_summary["issue_counts"]["missing_rate_threshold_violations"] == 1
        assert ph_summary["missing_count"] == 1
        assert ph_summary["missing_rate"] == 0.5
        assert ph_summary["exceeds_missing_rate_threshold"] is True


def test_allow_empty_string_works_with_legacy_schema_fields(tmp_path: Path) -> None:
    input_path = tmp_path / "legacy_mixed.tsv"
    schema_path = tmp_path / "legacy_mixed_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "allow-empty-string-legacy-mixed"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t\t50.2\t1\n"
        "S2\t118.3\t49.0\t0\n",
        encoding="utf-8",
    )
    schema = {
        "id_column": "sample_id",
        "required_columns": ["sample_id", "PH", "EH", "CC"],
        "numeric_columns": ["PH", "EH", "CC"],
        "allowed_values": {"CC": [0, 1, "0", "1"]},
        "missing_rate_thresholds": {"PH": 0.2},
        "column_rules": {"PH": {"allow_empty_string": True}},
    }
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 0, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    ph_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "PH"
    )

    assert file_summary["issue_counts"]["missing_values"] == 0
    assert file_summary["issue_counts"]["non_numeric_values"] == 0
    assert file_summary["issue_counts"]["invalid_allowed_values"] == 0
    assert file_summary["issue_counts"]["missing_rate_threshold_violations"] == 0
    assert ph_summary["missing_count"] == 0
    assert ph_summary["missing_rate_threshold"] == 0.2
    assert ph_summary["exceeds_missing_rate_threshold"] is False


def test_unique_column_rule_ignores_allow_empty_string_blanks(tmp_path: Path) -> None:
    input_path = tmp_path / "unique_allow_empty_string.tsv"
    schema_path = tmp_path / "unique_allow_empty_string_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "unique-allow-empty-string"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t\t50.2\t1\n"
        "S2\t\t49.0\t0\n"
        "S3\t118.3\t48.8\t1\n",
        encoding="utf-8",
    )
    schema = build_column_rules_schema()
    schema["column_rules"]["PH"]["allow_empty_string"] = True  # type: ignore[index]
    schema["column_rules"]["PH"]["unique"] = True  # type: ignore[index]
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 0, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    duplicate_column_values = (
        detail_dir / "duplicate_column_values.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()

    assert file_summary["issue_counts"]["missing_values"] == 0
    assert file_summary["issue_counts"]["duplicate_column_values"] == 0
    assert len(duplicate_column_values) == 1


def test_allow_empty_string_only_affects_target_column(tmp_path: Path) -> None:
    input_path = tmp_path / "target_column.tsv"
    schema_path = tmp_path / "target_column_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "allow-empty-string-target-column"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t\t\t1\n"
        "S2\t118.3\t49.0\t0\n",
        encoding="utf-8",
    )
    schema = build_column_rules_schema()
    schema["column_rules"]["PH"]["allow_empty_string"] = True  # type: ignore[index]
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    ph_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "PH"
    )
    eh_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "EH"
    )

    assert file_summary["issue_counts"]["missing_values"] == 1
    assert ph_summary["missing_count"] == 0
    assert eh_summary["missing_count"] == 1


def test_allow_empty_string_skips_numeric_validation_for_blank_only(tmp_path: Path) -> None:
    input_path = tmp_path / "numeric_interaction.tsv"
    schema_path = tmp_path / "numeric_interaction_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "allow-empty-string-numeric"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t\t50.2\t1\n"
        "S2\tbad\t49.0\t0\n"
        "S3\t118.3\t48.8\t1\n",
        encoding="utf-8",
    )
    schema = build_column_rules_schema()
    schema["column_rules"]["PH"]["allow_empty_string"] = True  # type: ignore[index]
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    ph_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "PH"
    )
    non_numeric_values = (
        detail_dir / "non_numeric_values.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()

    assert file_summary["issue_counts"]["missing_values"] == 0
    assert file_summary["issue_counts"]["non_numeric_values"] == 1
    assert ph_summary["missing_count"] == 0
    assert len(non_numeric_values) == 2
    assert non_numeric_values[1].endswith("\tbad")


def test_allow_empty_string_skips_allowed_values_validation_for_blank_only(tmp_path: Path) -> None:
    input_path = tmp_path / "allowed_values_interaction.tsv"
    schema_path = tmp_path / "allowed_values_interaction_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "allow-empty-string-allowed-values"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t\n"
        "S2\t118.3\t49.0\t2\n"
        "S3\t117.2\t48.1\t1\n",
        encoding="utf-8",
    )
    schema = build_column_rules_schema()
    schema["column_rules"]["CC"]["allow_empty_string"] = True  # type: ignore[index]
    schema_path.write_text(json.dumps(schema), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    cc_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "CC"
    )
    invalid_allowed_values = (
        detail_dir / "invalid_allowed_values.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()

    assert file_summary["issue_counts"]["missing_values"] == 0
    assert file_summary["issue_counts"]["non_numeric_values"] == 0
    assert file_summary["issue_counts"]["invalid_allowed_values"] == 1
    assert cc_summary["missing_count"] == 0
    assert len(invalid_allowed_values) == 2
    assert invalid_allowed_values[1].endswith("\t2.0")


def test_column_rules_override_legacy_fields_per_property(tmp_path: Path) -> None:
    input_path = tmp_path / "mixed_schema.tsv"
    schema_path = tmp_path / "mixed_schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "mixed-schema"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\tbad\t\t2\n"
        "S2\tbad\t48.8\t2\n",
        encoding="utf-8",
    )
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "required_columns": ["sample_id", "ZZ"],
                "numeric_columns": ["PH", "EH", "CC"],
                "allowed_values": {"CC": [0, 1, "0", "1"]},
                "missing_rate_thresholds": {"PH": 0.2},
                "column_rules": {
                    "PH": {"numeric": False},
                    "EH": {"missing_rate_threshold": 0.2},
                    "CC": {"allowed_values": [0, 1, 2, "0", "1", "2"]},
                    "ZZ": {"required": False},
                },
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    eh_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "EH"
    )

    assert file_summary["missing_required_columns"] == []
    assert file_summary["issue_counts"]["non_numeric_values"] == 0
    assert file_summary["issue_counts"]["invalid_allowed_values"] == 0
    assert file_summary["issue_counts"]["missing_rate_threshold_violations"] == 1
    assert eh_summary["missing_rate_threshold"] == 0.2
    assert eh_summary["exceeds_missing_rate_threshold"] is True


def test_single_file_mode_with_schema_and_sample_list(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    sample_list_path = tmp_path / "genotype_ids.txt"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "single"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    column_summary_path = output_root / "summary_columns.tsv"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t1\n"
        "S2\tNA\tbad\t2\n"
        "S9\t118.1\t48.8\t0\n",
        encoding="utf-8",
    )
    write_schema(schema_path)
    sample_list_path.write_text("S1\nS2\nS3\n", encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--sample-list",
        str(sample_list_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr
    assert report_path.exists()
    assert summary_path.exists()
    assert column_summary_path.exists()
    assert (detail_dir / "invalid_allowed_values.tsv").exists()
    assert (detail_dir / "missing_rate_threshold_violations.tsv").exists()

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    ph_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "PH"
    )
    sample_id_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "sample_id"
    )

    assert file_summary["issue_counts"]["non_numeric_values"] == 1
    assert file_summary["issue_counts"]["invalid_allowed_values"] == 1
    assert file_summary["issue_counts"]["missing_rate_threshold_violations"] == 1
    assert file_summary["issue_counts"]["phenotype_ids_missing_from_genotype"] == 1
    assert file_summary["issue_counts"]["genotype_ids_missing_from_phenotype"] == 1
    assert ph_summary["missing_count"] == 1
    assert ph_summary["missing_rate"] == 0.333333
    assert ph_summary["missing_rate_threshold"] == 0.2
    assert ph_summary["exceeds_missing_rate_threshold"] is True
    assert sample_id_summary["missing_rate_threshold"] is None

    invalid_values = (detail_dir / "invalid_allowed_values.tsv").read_text(encoding="utf-8")
    report = report_path.read_text(encoding="utf-8")
    column_summary = column_summary_path.read_text(encoding="utf-8")
    threshold_violations = (
        detail_dir / "missing_rate_threshold_violations.tsv"
    ).read_text(encoding="utf-8")
    missing_ids = (
        detail_dir / "phenotype_ids_missing_from_genotype.tsv"
    ).read_text(encoding="utf-8")

    assert "\t2\n" in invalid_values
    assert "#### Missingness by Column" in report
    assert "| PH | 1 | 0.333 | 0.200 | yes |" in report
    assert "missing_rate_threshold" in column_summary
    assert "PH" in threshold_violations
    assert "S9" in missing_ids


def test_missing_rate_equal_to_threshold_is_not_flagged(tmp_path: Path) -> None:
    input_path = tmp_path / "exact_threshold.tsv"
    schema_path = tmp_path / "schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "exact-threshold"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\tNA\t50.2\t1\n"
        "S2\t118.3\t49.0\t1\n"
        "S3\t117.1\t48.8\t0\n"
        "S4\t116.0\t47.5\t1\n",
        encoding="utf-8",
    )
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "required_columns": ["sample_id", "PH", "EH", "CC"],
                "numeric_columns": ["PH", "EH", "CC"],
                "allowed_values": {"CC": [0, 1, "0", "1"]},
                "missing_rate_thresholds": {"PH": 0.25},
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    ph_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "PH"
    )
    threshold_violations = (
        detail_dir / "missing_rate_threshold_violations.tsv"
    ).read_text(encoding="utf-8")

    assert file_summary["issue_counts"]["missing_rate_threshold_violations"] == 0
    assert ph_summary["missing_rate"] == 0.25
    assert ph_summary["missing_rate_threshold"] == 0.25
    assert ph_summary["exceeds_missing_rate_threshold"] is False
    assert "PH" not in threshold_violations


def test_schema_rejects_non_numeric_threshold_value(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-threshold-type" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "missing_rate_thresholds": {"PH": "high"},
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert (
        "Schema field 'missing_rate_thresholds' values must be numbers between 0 and 1."
        in result.stderr
    )


def test_schema_rejects_non_mapping_column_rules(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-column-rules" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "column_rules": ["PH"],
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Schema field 'column_rules' must be an object mapping column names" in result.stderr


def test_schema_rejects_non_object_column_rule_entry(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-column-rule-entry" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "column_rules": {"PH": "numeric"},
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Schema field 'column_rules' entry for 'PH' must be an object." in result.stderr


def test_schema_rejects_non_boolean_allow_empty_string_column_rule(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-allow-empty-string" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "column_rules": {
                    "PH": {"allow_empty_string": "yes"},
                },
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Schema field 'column_rules.PH.allow_empty_string' must be a boolean." in result.stderr


def test_schema_rejects_non_string_regex_column_rule(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-regex-type" / "report.md"

    write_example_input(input_path)
    write_fixture_schema(schema_path, "bad_regex_type.json")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Schema field 'column_rules.CODE.regex' must be a string." in result.stderr


def test_schema_rejects_invalid_regex_pattern(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-regex-pattern" / "report.md"

    write_example_input(input_path)
    write_fixture_schema(schema_path, "bad_regex_pattern.json")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert (
        "Schema field 'column_rules.CODE.regex' must be a valid regular expression."
        in result.stderr
    )


def test_schema_rejects_non_boolean_unique_column_rule(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-unique" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "column_rules": {
                    "PH": {"unique": "yes"},
                },
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Schema field 'column_rules.PH.unique' must be a boolean." in result.stderr


def test_schema_rejects_boolean_min_column_rule(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-min-bool" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "column_rules": {
                    "PH": {"min": True},
                },
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert (
        "Schema field 'column_rules.PH.min' must be a finite number, not a boolean."
        in result.stderr
    )


def test_schema_rejects_negative_min_length_column_rule(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-min-length" / "report.md"

    write_example_input(input_path)
    write_fixture_schema(schema_path, "bad_min_length_negative.json")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert (
        "Schema field 'column_rules.CODE.min_length' must be a non-negative integer."
        in result.stderr
    )


def test_schema_rejects_non_numeric_max_column_rule(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-max-type" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "column_rules": {
                    "PH": {"max": "high"},
                },
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Schema field 'column_rules.PH.max' must be a finite number." in result.stderr


def test_schema_rejects_non_integer_max_length_column_rule(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-max-length" / "report.md"

    write_example_input(input_path)
    write_fixture_schema(schema_path, "bad_max_length_float.json")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert (
        "Schema field 'column_rules.CODE.max_length' must be a non-negative integer."
        in result.stderr
    )


def test_schema_rejects_column_rule_min_greater_than_max(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-range-order" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "column_rules": {
                    "PH": {"min": 10, "max": 5},
                },
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Schema field 'column_rules.PH' must satisfy min <= max." in result.stderr


def test_schema_rejects_column_rule_min_length_greater_than_max_length(
    tmp_path: Path,
) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-length-order" / "report.md"

    write_example_input(input_path)
    write_fixture_schema(schema_path, "bad_length_order.json")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert (
        "Schema field 'column_rules.CODE' must satisfy min_length <= max_length."
        in result.stderr
    )


def test_schema_rejects_unique_on_active_id_column(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-unique-id-column" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "PH",
                "column_rules": {
                    "PH": {"unique": True},
                },
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "column_rules.PH.unique" in result.stderr
    assert "already has built-in duplicate checking" in result.stderr


def test_schema_allows_false_unique_on_active_id_column(tmp_path: Path) -> None:
    input_path = tmp_path / "id_column_unique_false.tsv"
    schema_path = tmp_path / "schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "id-column-unique-false"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "PH\tEH\tCC\n"
        "S1\t50.2\t1\n"
        "S1\t49.0\t0\n"
        "S2\t48.8\t1\n",
        encoding="utf-8",
    )
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "PH",
                "column_rules": {
                    "PH": {"unique": False},
                },
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    duplicate_column_values = (
        detail_dir / "duplicate_column_values.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()

    assert file_summary["issue_counts"]["duplicate_sample_ids"] == 2
    assert file_summary["issue_counts"]["duplicate_column_values"] == 0
    assert len(duplicate_column_values) == 1


def test_schema_rejects_string_rules_on_effective_numeric_column(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-string-rule-numeric" / "report.md"

    write_example_input(input_path)
    write_fixture_schema(schema_path, "bad_string_rule_numeric_column.json")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Schema field 'column_rules.PH.regex' is not allowed" in result.stderr
    assert "numeric after applying schema defaults and overrides" in result.stderr


def test_schema_rejects_non_numeric_column_rule_missing_rate_threshold(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-column-rule-threshold" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "column_rules": {
                    "PH": {"missing_rate_threshold": "high"},
                },
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert (
        "Schema field 'column_rules.PH.missing_rate_threshold' values must be numbers "
        "between 0 and 1."
    ) in result.stderr


def test_schema_rejects_nan_threshold_value(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-threshold-nan" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        '{"id_column": "sample_id", "missing_rate_thresholds": {"PH": NaN}}',
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Invalid schema JSON in" in result.stderr
    assert "unsupported JSON constant 'NaN'" in result.stderr
    assert not report_path.exists()


def test_schema_rejects_threshold_outside_zero_to_one_range(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-threshold-range" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "missing_rate_thresholds": {"PH": 1.2},
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Schema field 'missing_rate_thresholds' values must be between 0 and 1." in result.stderr


def test_schema_rejects_non_finite_numeric_threshold_value(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-threshold-non-finite" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        '{"id_column": "sample_id", "missing_rate_thresholds": {"PH": 1e9999}}',
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert (
        "Schema field 'missing_rate_thresholds' values must be finite numbers between 0 and 1."
        in result.stderr
    )
    assert not report_path.exists()


def test_schema_rejects_threshold_below_zero(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-threshold-negative" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "missing_rate_thresholds": {"PH": -0.1},
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Schema field 'missing_rate_thresholds' values must be between 0 and 1." in result.stderr


def test_schema_rejects_non_object_missing_rate_thresholds(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-threshold-object" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "missing_rate_thresholds": ["PH"],
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Schema field 'missing_rate_thresholds' must be an object." in result.stderr


def test_schema_rejects_non_list_required_columns(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-required-columns" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "required_columns": "sample_id",
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Schema field 'required_columns' must be a list of strings." in result.stderr


def test_schema_rejects_non_list_numeric_columns(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-numeric-columns" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "numeric_columns": "PH",
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Schema field 'numeric_columns' must be a list of strings." in result.stderr


def test_schema_rejects_non_mapping_allowed_values(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-allowed-values" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "allowed_values": ["CC"],
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert (
        "Schema field 'allowed_values' must be an object mapping column names to lists "
        "of allowed values."
    ) in result.stderr


def test_schema_rejects_non_string_id_column(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-id-column" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": 123,
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Schema field 'id_column' must be a non-empty string." in result.stderr


def test_schema_rejects_malformed_json(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-json" / "report.md"

    write_example_input(input_path)
    schema_path.write_text('{"id_column": "sample_id",', encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Invalid schema JSON in" in result.stderr
    assert not report_path.exists()


def test_schema_rejects_non_object_root(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-schema-root" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(json.dumps(["sample_id", "PH"]), encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Schema must be a JSON object" in result.stderr


def test_schema_rejects_non_list_allowed_values_entry(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-allowed-values-entry" / "report.md"

    write_example_input(input_path)
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "allowed_values": {"CC": "0"},
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Entry for 'CC' has type str." in result.stderr


def test_multiple_thresholded_columns_are_flagged_in_one_file(tmp_path: Path) -> None:
    input_path = tmp_path / "multiple_thresholds.tsv"
    schema_path = tmp_path / "schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "multiple-thresholds"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t\t\t1\n"
        "S2\t\t49.0\t1\n"
        "S3\t117.1\t\t0\n",
        encoding="utf-8",
    )
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_id",
                "required_columns": ["sample_id", "PH", "EH", "CC"],
                "numeric_columns": ["PH", "EH", "CC"],
                "allowed_values": {"CC": [0, 1, "0", "1"]},
                "missing_rate_thresholds": {"PH": 0.2, "EH": 0.2},
            }
        ),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    ph_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "PH"
    )
    eh_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "EH"
    )
    threshold_violations = (
        detail_dir / "missing_rate_threshold_violations.tsv"
    ).read_text(encoding="utf-8")

    assert file_summary["issue_counts"]["missing_rate_threshold_violations"] == 2
    assert ph_summary["missing_rate"] == 0.666667
    assert ph_summary["exceeds_missing_rate_threshold"] is True
    assert eh_summary["missing_rate"] == 0.666667
    assert eh_summary["exceeds_missing_rate_threshold"] is True
    assert "PH" in threshold_violations
    assert "EH" in threshold_violations


def test_checked_in_schema_missing_rate_thresholds_are_applied(tmp_path: Path) -> None:
    input_path = tmp_path / "repo_schema_thresholds.tsv"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "repo-schema-thresholds"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t\t50.2\t1\n"
        "S2\t\t\t1\n"
        "S3\t\t48.8\t0\n"
        "S4\t116.0\t47.5\t1\n",
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(ROOT / "config" / "schema.json"),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    ph_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "PH"
    )
    eh_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "EH"
    )
    threshold_violations = (
        detail_dir / "missing_rate_threshold_violations.tsv"
    ).read_text(encoding="utf-8")

    assert file_summary["issue_counts"]["missing_rate_threshold_violations"] == 1
    assert ph_summary["missing_rate"] == 0.75
    assert ph_summary["missing_rate_threshold"] == 0.5
    assert ph_summary["exceeds_missing_rate_threshold"] is True
    assert eh_summary["missing_rate"] == 0.25
    assert eh_summary["missing_rate_threshold"] == 0.5
    assert eh_summary["exceeds_missing_rate_threshold"] is False
    assert "PH" in threshold_violations
    assert "EH" not in threshold_violations


def test_checked_in_column_rules_schema_is_applied(tmp_path: Path) -> None:
    input_path = tmp_path / "repo_column_rules_schema.tsv"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "repo-column-rules-schema"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tCC\n"
        "S1\t\t1\n"
        "S2\t\tbad\n"
        "S3\tbad\t0\n",
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(ROOT / "config" / "schema_column_rules.json"),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    ph_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "PH"
    )

    assert file_summary["missing_required_columns"] == ["EH"]
    assert file_summary["issue_counts"]["missing_required_columns"] == 1
    assert file_summary["issue_counts"]["non_numeric_values"] == 2
    assert file_summary["issue_counts"]["invalid_allowed_values"] == 1
    assert file_summary["issue_counts"]["missing_rate_threshold_violations"] == 1
    assert ph_summary["missing_rate"] == 0.666667
    assert ph_summary["missing_rate_threshold"] == 0.5
    assert ph_summary["exceeds_missing_rate_threshold"] is True


def test_checked_in_range_rules_schema_is_applied(tmp_path: Path) -> None:
    input_path = tmp_path / "repo_range_rules_schema.tsv"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "repo-range-rules-schema"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        (ROOT / "data" / "example.tsv").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(ROOT / "config" / "schema_range_rules.json"),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    out_of_range_values = (
        detail_dir / "out_of_range_values.tsv"
    ).read_text(encoding="utf-8").strip().splitlines()

    assert file_summary["issue_counts"]["missing_values"] == 1
    assert file_summary["issue_counts"]["non_numeric_values"] == 1
    assert file_summary["issue_counts"]["out_of_range_values"] == 0
    assert len(out_of_range_values) == 1


def test_checked_in_string_rules_schema_is_applied(tmp_path: Path) -> None:
    input_path = tmp_path / "repo_string_rules_schema.tsv"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "repo-string-rules-schema"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tvisit_code\n"
        "S1\tVISIT_A1\n"
        "S2\tBADCODE1\n"
        "S3\tVISIT_1234567\n",
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(CONFIG_DIR / "schema_string_rules.json"),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    regex_fieldnames, regex_rows = read_tsv_rows(detail_dir / "regex_mismatches.tsv")
    length_fieldnames, length_rows = read_tsv_rows(detail_dir / "length_violations.tsv")

    assert file_summary["issue_counts"]["regex_mismatches"] == 1
    assert file_summary["issue_counts"]["length_violations"] == 1
    assert regex_fieldnames == ["source_file", "column", "row", "value", "regex"]
    assert regex_rows == [
        {
            "source_file": "repo_string_rules_schema.tsv",
            "column": "visit_code",
            "row": "2",
            "value": "BADCODE1",
            "regex": "^VISIT_[A-Z0-9]+$",
        }
    ]
    assert length_fieldnames == [
        "source_file",
        "column",
        "row",
        "value",
        "length",
        "min_length",
        "max_length",
    ]
    assert length_rows == [
        {
            "source_file": "repo_string_rules_schema.tsv",
            "column": "visit_code",
            "row": "3",
            "value": "VISIT_1234567",
            "length": "13",
            "min_length": "8",
            "max_length": "12",
        }
    ]


def test_checked_in_unique_rules_schema_is_applied(tmp_path: Path) -> None:
    input_path = tmp_path / "repo_unique_rules_schema.tsv"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "repo-unique-rules-schema"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tplate_well\n"
        "S1\tA01\n"
        "S2\tB02\n"
        "S3\tB02\n",
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(CONFIG_DIR / "schema_unique_rules.json"),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    duplicate_fieldnames, duplicate_rows = read_tsv_rows(
        detail_dir / "duplicate_column_values.tsv"
    )

    assert file_summary["issue_counts"]["duplicate_column_values"] == 2
    assert duplicate_fieldnames == [
        "source_file",
        "column",
        "value",
        "duplicate_count",
    ]
    assert duplicate_rows == [
        {
            "source_file": "repo_unique_rules_schema.tsv",
            "column": "plate_well",
            "value": "B02",
            "duplicate_count": "2",
        },
    ]


def test_checked_in_advanced_schema_is_applied(tmp_path: Path) -> None:
    input_path = tmp_path / "repo_advanced_schema.tsv"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "repo-advanced-schema"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tvisit_code\tstudy_site\tPH\tEH\tCC\tcomment\n"
        "S1\tVISIT_A1\tSITE_CA\t120.5\t50.2\t1\tbaseline\n"
        "S2\tVISIT_B2\tSITE_WA\t118.3\t49.0\t0\t\n"
        "S3\tVISIT_C3\tSITE_OR\t117.1\t48.8\t1\tfollowup\n",
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(CONFIG_DIR / "schema_advanced.json"),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 0, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    file_summary = summary["files"][0]
    visit_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "visit_code"
    )
    comment_summary = next(
        row for row in file_summary["column_summary"] if row["column"] == "comment"
    )

    assert_summary_version_metadata(summary)
    assert file_summary["status"] == "clean"
    assert file_summary["has_qc_issues"] is False
    assert file_summary["issue_counts"]["missing_values"] == 0
    assert file_summary["issue_counts"]["duplicate_column_values"] == 0
    assert file_summary["issue_counts"]["regex_mismatches"] == 0
    assert file_summary["issue_counts"]["length_violations"] == 0
    assert file_summary["issue_counts"]["out_of_range_values"] == 0
    assert file_summary["issue_counts"]["invalid_allowed_values"] == 0
    assert file_summary["issue_counts"]["missing_rate_threshold_violations"] == 0
    assert visit_summary["missing_count"] == 0
    assert comment_summary["missing_count"] == 0


def test_directory_mode_aggregates_files(tmp_path: Path) -> None:
    input_dir = tmp_path / "data"
    batch_dir = input_dir / "batch"
    schema_path = tmp_path / "schema.json"
    sample_list_path = tmp_path / "genotype_ids.txt"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "batch"
    report_path = output_root / "batch_report.md"
    summary_path = output_root / "batch_summary.json"
    batch_summary_path = output_root / "batch_summary.tsv"
    detail_dir = output_root / "issues"

    batch_dir.mkdir(parents=True)
    (input_dir / "example.tsv").write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t1\n"
        "S1\t121.0\t49.0\t1\n",
        encoding="utf-8",
    )
    (batch_dir / "example2.tsv").write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S3\t127.8\t54.0\t0\n"
        "S6\t126.0\t53.8\t1\n",
        encoding="utf-8",
    )
    write_schema(schema_path)
    sample_list_path.write_text("S3\nS6\n", encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_dir),
        "--schema",
        str(schema_path),
        "--sample-list",
        str(sample_list_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert batch_summary_path.exists()
    batch_summary_columns, batch_summary_rows = read_tsv_rows(batch_summary_path)
    genotype_missing = (
        detail_dir / "genotype_ids_missing_from_phenotype.tsv"
    ).read_text(encoding="utf-8")
    files_by_source = {
        file_summary["source_file"]: file_summary for file_summary in summary["files"]
    }

    assert_summary_version_metadata(summary)
    assert summary["status"] == "qc_issues"
    assert summary["has_qc_issues"] is True
    assert summary["files_processed"] == 2
    assert summary["files_clean"] == 1
    assert summary["files_with_qc_issues"] == 1
    assert (
        sum(1 for file_summary in summary["files"] if file_summary["has_qc_issues"])
        == summary["files_with_qc_issues"]
    )
    assert summary["files_processed"] - summary["files_with_qc_issues"] == summary["files_clean"]
    assert [file_summary["source_file"] for file_summary in summary["files"]] == [
        "batch/example2.tsv",
        "example.tsv",
    ]
    assert files_by_source["example.tsv"]["status"] == "qc_issues"
    assert files_by_source["example.tsv"]["has_qc_issues"] is True
    assert files_by_source["batch/example2.tsv"]["status"] == "clean"
    assert files_by_source["batch/example2.tsv"]["has_qc_issues"] is False
    assert batch_summary_columns == EXPECTED_BATCH_SUMMARY_COLUMNS
    assert batch_summary_rows == build_expected_batch_summary_rows(summary)
    assert "source_file" in genotype_missing
    assert "example.tsv" in genotype_missing


def test_missing_required_columns_are_reported(tmp_path: Path) -> None:
    input_path = tmp_path / "missing_column.tsv"
    schema_path = tmp_path / "schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "missing-columns"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\n"
        "S1\t120.5\t50.2\n",
        encoding="utf-8",
    )
    write_schema(schema_path)

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(schema_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 2, result.stderr

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    missing_columns = (
        detail_dir / "missing_required_columns.tsv"
    ).read_text(encoding="utf-8")

    assert summary["files"][0]["missing_required_columns"] == ["CC"]
    assert "CC" in missing_columns


def test_bad_schema_path_returns_error(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "bad-schema" / "report.md"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t1\n",
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--schema",
        str(tmp_path / "missing-schema.json"),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "Schema file not found" in result.stderr


def test_empty_directory_returns_error(tmp_path: Path) -> None:
    input_dir = tmp_path / "empty"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "empty-dir" / "report.md"
    input_dir.mkdir()

    result = run_cli(
        "--input",
        str(input_dir),
        "--report-out",
        str(report_path),
    )

    assert result.returncode == 1
    assert "No CSV or TSV files found" in result.stderr


def test_outputs_must_stay_under_reports(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t1\n",
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--report-out",
        str(tmp_path / "outside-report.md"),
    )

    assert result.returncode == 1
    assert "Output path must stay under" in result.stderr

    safe_report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "safe" / "report.md"

    result = run_cli(
        "--input",
        str(input_path),
        "--report-out",
        str(safe_report_path),
        "--summary-out",
        str(tmp_path / "outside-summary.json"),
    )

    assert result.returncode == 1
    assert "Output path must stay under" in result.stderr

    custom_reports_root = tmp_path / "custom-reports"
    result = run_cli(
        "--input",
        str(input_path),
        "--reports-root",
        str(custom_reports_root),
        "--report-out",
        str(safe_report_path),
    )

    assert result.returncode == 1
    assert "Output path must stay under" in result.stderr

    result = run_cli(
        "--input",
        str(input_path),
        "--report-out",
        str(safe_report_path),
        "--detail-dir",
        str(tmp_path / "outside-issues"),
    )

    assert result.returncode == 1
    assert "Output path must stay under" in result.stderr


def test_custom_reports_root_allows_outputs_and_records_relative_summary_paths(
    tmp_path: Path,
) -> None:
    input_path = tmp_path / "custom-root.tsv"
    reports_root = tmp_path / "custom-reports"
    output_root = reports_root / "pytest" / tmp_path.name / "custom-root"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    column_summary_path = output_root / "summary_columns.tsv"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t1\n",
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--reports-root",
        str(reports_root),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
    )

    assert result.returncode == 0, result.stderr
    assert report_path.exists()
    assert summary_path.exists()
    assert column_summary_path.exists()
    assert (detail_dir / "missing_required_columns.tsv").exists()

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["summary_path"] == summary_path.relative_to(reports_root).as_posix()
    assert summary["column_summary_path"] == column_summary_path.relative_to(
        reports_root
    ).as_posix()

