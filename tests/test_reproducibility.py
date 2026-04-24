from __future__ import annotations

import os
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def infer_reports_root(args: tuple[str, ...]) -> str | None:
    output_flags = {"--out", "--report-out", "--summary-out", "--detail-dir", "--out-dir"}
    for index, arg in enumerate(args[:-1]):
        if arg not in output_flags:
            continue
        path = Path(args[index + 1])
        candidate = path if path.name == "reports" else next(
            (parent for parent in [path, *path.parents] if parent.name == "reports"),
            None,
        )
        if candidate is not None:
            return str(candidate)
    return None


def relative_output_path(path: Path, reports_root: Path) -> str:
    return path.relative_to(reports_root).as_posix()


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    command_args = list(args)
    if "--reports-root" not in command_args:
        reports_root = infer_reports_root(args)
        if reports_root is not None:
            command_args.extend(["--reports-root", reports_root])
    return subprocess.run(
        [sys.executable, str(ROOT / "src" / "phenotype_qc.py"), *command_args],
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
    )


def run_powershell_script(
    script_name: str,
    *args: str,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(ROOT / "scripts" / script_name),
            *args,
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=cwd or ROOT,
        env=env,
    )


def test_test_script_propagates_pytest_exit_code(tmp_path: Path) -> None:
    wrapper_dir = tmp_path / "bin"
    wrapper_dir.mkdir()
    fake_python = wrapper_dir / "fake-python.cmd"
    fake_python.write_text("@echo off\r\nexit /b 7\r\n", encoding="utf-8")

    result = run_powershell_script(
        "test.ps1",
        "-PythonExecutable",
        str(fake_python),
        cwd=tmp_path,
    )

    assert result.returncode == 7


def write_schema(path: Path) -> None:
    path.write_text(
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


def collect_output_bytes(output_root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(output_root).as_posix(): path.read_bytes()
        for path in sorted(output_root.rglob("*"))
        if path.is_file()
    }


def test_repeated_runs_produce_identical_outputs(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    sample_list_path = tmp_path / "genotype_ids.txt"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "repeated"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S2\t\t\t1\n"
        "S1\t120.5\t50.2\t1\n"
        "S3\t118.3\t49.0\t0\n",
        encoding="utf-8",
    )
    write_schema(schema_path)
    sample_list_path.write_text("S1\nS2\nS3\n", encoding="utf-8")

    args = (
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

    first_result = run_cli(*args)
    assert first_result.returncode == 2, first_result.stderr

    first_outputs = collect_output_bytes(output_root)
    assert first_outputs
    for content in first_outputs.values():
        assert b"\r\n" not in content

    second_result = run_cli(*args)
    assert second_result.returncode == 2, second_result.stderr

    second_outputs = collect_output_bytes(output_root)
    assert second_outputs == first_outputs


def test_directory_summary_file_order_is_stable(tmp_path: Path) -> None:
    input_dir = tmp_path / "data"
    nested_dir = input_dir / "batch"
    schema_path = tmp_path / "schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "stable-order"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    nested_dir.mkdir(parents=True)
    (input_dir / "zeta.tsv").write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t1\n",
        encoding="utf-8",
    )
    (input_dir / "alpha.tsv").write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S2\t118.3\t49.0\t1\n",
        encoding="utf-8",
    )
    (nested_dir / "beta.tsv").write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S3\t117.1\t48.8\t0\n",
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
    assert [file_summary["source_file"] for file_summary in summary["files"]] == [
        "alpha.tsv",
        "batch/beta.tsv",
        "zeta.tsv",
    ]


def test_run_example_script_writes_expected_outputs(tmp_path: Path) -> None:
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "example-script"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"

    result = run_powershell_script(
        "run_example.ps1",
        "-PythonExecutable",
        sys.executable,
        "-ReportsRoot",
        str(tmp_path / "reports"),
        "-ReportOut",
        str(report_path),
        "-SummaryOut",
        str(summary_path),
        "-DetailDir",
        str(detail_dir),
        cwd=tmp_path,
    )

    assert result.returncode == 2, result.stderr
    assert report_path.exists()
    assert summary_path.exists()
    assert (detail_dir / "missing_rate_threshold_violations.tsv").exists()

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["input"].endswith("data\\example.tsv") or summary["input"].endswith(
        "data/example.tsv"
    )


def test_run_example_script_prefers_console_script_when_available(tmp_path: Path) -> None:
    wrapper_dir = tmp_path / "bin"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "example-script-console"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"
    marker = "USING_FAKE_PHENOTYPE_QC_ENTRYPOINT"

    wrapper_dir.mkdir()
    (wrapper_dir / "python-fallback.cmd").write_text(
        "@echo off\r\n"
        f"\"{sys.executable}\" %*\r\n",
        encoding="utf-8",
    )
    (wrapper_dir / "phenotype-qc.cmd").write_text(
        "@echo off\r\n"
        f"echo {marker}\r\n"
        f"set \"PYTHONPATH={ROOT / 'src'};%PYTHONPATH%\"\r\n"
        f"\"{sys.executable}\" -m phenotype_qc %*\r\n",
        encoding="utf-8",
    )

    env = os.environ.copy()
    env["PATH"] = str(wrapper_dir) + os.pathsep + env.get("PATH", "")

    result = run_powershell_script(
        "run_example.ps1",
        "-PythonExecutable",
        "python-fallback",
        "-ReportsRoot",
        str(tmp_path / "reports"),
        "-ReportOut",
        str(report_path),
        "-SummaryOut",
        str(summary_path),
        "-DetailDir",
        str(detail_dir),
        cwd=tmp_path,
        env=env,
    )

    assert result.returncode == 2, result.stderr
    assert marker in result.stdout
    assert report_path.exists()
    assert summary_path.exists()
    assert (detail_dir / "missing_rate_threshold_violations.tsv").exists()


def test_run_batch_demo_script_writes_fixed_outputs(tmp_path: Path) -> None:
    output_root = tmp_path / "reports" / "batch_demo"
    report_path = output_root / "batch_report.md"
    summary_path = output_root / "batch_summary.json"
    column_summary_path = output_root / "batch_summary_columns.tsv"
    batch_summary_path = output_root / "batch_summary.tsv"
    detail_dir = output_root / "issues"

    result = run_powershell_script(
        "run_batch_demo.ps1",
        "-PythonExecutable",
        sys.executable,
        "-ReportsRoot",
        str(tmp_path / "reports"),
        cwd=tmp_path,
    )

    assert result.returncode == 2, result.stderr
    assert report_path.exists()
    assert summary_path.exists()
    assert column_summary_path.exists()
    assert batch_summary_path.exists()
    assert (detail_dir / "missing_rate_threshold_violations.tsv").exists()
    assert f"Batch demo report: {report_path}" in result.stdout
    assert f"Batch demo summary: {summary_path}" in result.stdout
    assert f"Batch demo batch summary: {batch_summary_path}" in result.stdout
    assert f"Batch demo detail directory: {detail_dir}" in result.stdout

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    reports_root = tmp_path / "reports"

    assert summary["files_processed"] == 2
    assert summary["summary_path"] == relative_output_path(summary_path, reports_root)
    assert summary["column_summary_path"] == relative_output_path(
        column_summary_path,
        reports_root,
    )
    assert summary["status"] == "qc_issues"
    assert summary["has_qc_issues"] is True


def test_run_batch_demo_script_prefers_console_script_when_available(
    tmp_path: Path,
) -> None:
    wrapper_dir = tmp_path / "bin"
    output_root = tmp_path / "reports" / "batch_demo"
    summary_path = output_root / "batch_summary.json"
    batch_summary_path = output_root / "batch_summary.tsv"
    marker = "USING_FAKE_BATCH_DEMO_ENTRYPOINT"

    wrapper_dir.mkdir()
    (wrapper_dir / "python-fallback.cmd").write_text(
        "@echo off\r\n"
        f"\"{sys.executable}\" %*\r\n",
        encoding="utf-8",
    )
    (wrapper_dir / "phenotype-qc.cmd").write_text(
        "@echo off\r\n"
        f"echo {marker}\r\n"
        f"set \"PYTHONPATH={ROOT / 'src'};%PYTHONPATH%\"\r\n"
        f"\"{sys.executable}\" -m phenotype_qc %*\r\n",
        encoding="utf-8",
    )

    env = os.environ.copy()
    env["PATH"] = str(wrapper_dir) + os.pathsep + env.get("PATH", "")

    result = run_powershell_script(
        "run_batch_demo.ps1",
        "-PythonExecutable",
        "python-fallback",
        "-ReportsRoot",
        str(tmp_path / "reports"),
        cwd=tmp_path,
        env=env,
    )

    assert result.returncode == 2, result.stderr
    assert marker in result.stdout
    assert summary_path.exists()
    assert batch_summary_path.exists()


def test_release_check_script_writes_expected_outputs_when_tests_are_skipped(
    tmp_path: Path,
) -> None:
    output_root = tmp_path / "reports" / "release_check"
    single_report_path = output_root / "single" / "report.md"
    single_summary_path = output_root / "single" / "summary.json"
    batch_report_path = output_root / "batch" / "report.md"
    batch_summary_path = output_root / "batch" / "summary.json"
    batch_batch_summary_path = output_root / "batch" / "batch_summary.tsv"

    result = run_powershell_script(
        "release_check.ps1",
        "-PythonExecutable",
        sys.executable,
        "-ReportsRoot",
        str(tmp_path / "reports"),
        "-SkipTests",
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    assert single_report_path.exists()
    assert single_summary_path.exists()
    assert batch_report_path.exists()
    assert batch_summary_path.exists()
    assert batch_batch_summary_path.exists()
    assert "Release check passed." in result.stdout
    assert f"Single-file report: {single_report_path}" in result.stdout
    assert f"Batch batch summary: {batch_batch_summary_path}" in result.stdout


def test_release_check_script_prefers_console_script_when_available(
    tmp_path: Path,
) -> None:
    wrapper_dir = tmp_path / "bin"
    output_root = tmp_path / "reports" / "release_check"
    single_summary_path = output_root / "single" / "summary.json"
    batch_summary_path = output_root / "batch" / "summary.json"
    batch_batch_summary_path = output_root / "batch" / "batch_summary.tsv"
    marker = "USING_FAKE_RELEASE_CHECK_ENTRYPOINT"

    wrapper_dir.mkdir()
    (wrapper_dir / "python-fallback.cmd").write_text(
        "@echo off\r\n"
        f"\"{sys.executable}\" %*\r\n",
        encoding="utf-8",
    )
    (wrapper_dir / "phenotype-qc.cmd").write_text(
        "@echo off\r\n"
        f"echo {marker}\r\n"
        f"set \"PYTHONPATH={ROOT / 'src'};%PYTHONPATH%\"\r\n"
        f"\"{sys.executable}\" -m phenotype_qc %*\r\n",
        encoding="utf-8",
    )

    env = os.environ.copy()
    env["PATH"] = str(wrapper_dir) + os.pathsep + env.get("PATH", "")

    result = run_powershell_script(
        "release_check.ps1",
        "-PythonExecutable",
        "python-fallback",
        "-ReportsRoot",
        str(tmp_path / "reports"),
        "-SkipTests",
        cwd=tmp_path,
        env=env,
    )

    assert result.returncode == 0, result.stderr
    assert marker in result.stdout
    assert single_summary_path.exists()
    assert batch_summary_path.exists()
    assert batch_batch_summary_path.exists()


def test_print_summary_status_script_reports_expected_fields(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    schema_path = tmp_path / "schema.json"
    output_root = tmp_path / "reports" / "pytest" / tmp_path.name / "print-summary-status"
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

    run_result = run_cli(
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

    assert run_result.returncode == 0, run_result.stderr

    result = run_powershell_script(
        "print_summary_status.ps1",
        "-SummaryPath",
        str(summary_path),
        cwd=tmp_path,
    )

    summary = json.loads(summary_path.read_text(encoding="utf-8"))

    assert result.returncode == 0, result.stderr
    assert f"Summary: {summary_path}" in result.stdout
    assert f"Tool version: {summary['tool_version']}" in result.stdout
    assert (
        f"Summary schema version: {summary['summary_schema_version']}" in result.stdout
    )
    assert f"Status: {summary['status']}" in result.stdout
    assert f"Has QC issues: {summary['has_qc_issues']}" in result.stdout
    assert f"Files processed: {summary['files_processed']}" in result.stdout
    assert f"Files clean: {summary['files_clean']}" in result.stdout
    assert (
        f"Files with QC issues: {summary['files_with_qc_issues']}" in result.stdout
    )


def test_print_summary_status_script_fails_when_expected_fields_are_missing(
    tmp_path: Path,
) -> None:
    summary_path = tmp_path / "bad-summary.json"
    summary_path.write_text(
        json.dumps(
            {
                "tool_version": "0.1.0",
                "status": "clean",
            }
        ),
        encoding="utf-8",
    )

    result = run_powershell_script(
        "print_summary_status.ps1",
        "-SummaryPath",
        str(summary_path),
        cwd=tmp_path,
    )

    assert result.returncode == 1
    assert "missing expected field" in result.stderr
    assert "summary_schema_version" in result.stderr


def test_print_summary_status_script_fails_for_invalid_json(tmp_path: Path) -> None:
    summary_path = tmp_path / "bad-summary.json"
    summary_path.write_text("{not-json}", encoding="utf-8")

    result = run_powershell_script(
        "print_summary_status.ps1",
        "-SummaryPath",
        str(summary_path),
        cwd=tmp_path,
    )

    assert result.returncode == 1
    assert "not valid JSON" in result.stderr

