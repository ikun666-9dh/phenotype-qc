from __future__ import annotations

import os
import json
import subprocess
import sys
import tomllib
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


def build_module_env() -> dict[str, str]:
    env = os.environ.copy()
    src_path = str(ROOT / "src")
    existing_pythonpath = env.get("PYTHONPATH")
    env["PYTHONPATH"] = (
        src_path
        if not existing_pythonpath
        else src_path + os.pathsep + existing_pythonpath
    )
    return env


def run_module_cli(*args: str) -> subprocess.CompletedProcess[str]:
    command_args = list(args)
    if "--reports-root" not in command_args:
        reports_root = infer_reports_root(args)
        if reports_root is not None:
            command_args.extend(["--reports-root", reports_root])
    return subprocess.run(
        [sys.executable, "-m", "phenotype_qc", *command_args],
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
        env=build_module_env(),
    )


def read_source_version() -> str:
    namespace: dict[str, str] = {}
    exec((ROOT / "src" / "phenotype_qc_version.py").read_text(encoding="utf-8"), namespace)
    return namespace["__version__"]


def test_module_version_flag_prints_source_version() -> None:
    version = read_source_version()

    result = run_module_cli("--version")

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == version
    assert result.stderr == ""


def test_direct_and_module_version_flags_match_single_source_version() -> None:
    version = read_source_version()

    direct_result = run_cli("--version")
    module_result = run_module_cli("--version")

    assert direct_result.returncode == 0, direct_result.stderr
    assert module_result.returncode == 0, module_result.stderr
    assert direct_result.stdout.strip() == version
    assert module_result.stdout.strip() == version
    assert direct_result.stderr == ""
    assert module_result.stderr == ""


def test_legacy_out_still_writes_companion_outputs(tmp_path: Path) -> None:
    input_path = tmp_path / "example.tsv"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "report.md"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t1\n"
        "S2\t118.3\t49.0\t1\n"
        "S2\tNA\t48.8\t0\n"
        "S4\tbad\t47.5\t1\n",
        encoding="utf-8",
    )

    result = run_cli("--input", str(input_path), "--out", str(report_path))

    assert result.returncode == 2, result.stderr
    assert report_path.exists()
    assert report_path.with_suffix(".json").exists()
    assert (report_path.parent / "issues" / "duplicate_sample_ids.tsv").exists()

    report = report_path.read_text(encoding="utf-8")
    summary = json.loads(report_path.with_suffix(".json").read_text(encoding="utf-8"))

    assert "# Phenotype QC Report" in report
    assert summary["files_processed"] == 1
    assert summary["files"][0]["issue_counts"]["duplicate_sample_ids"] == 2
    assert summary["files"][0]["issue_counts"]["non_numeric_values"] == 1


def test_module_entry_point_runs_cli_and_writes_outputs(tmp_path: Path) -> None:
    input_path = tmp_path / "module_example.tsv"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "module-report.md"

    input_path.write_text(
        "sample_id\tPH\tEH\tCC\n"
        "S1\t120.5\t50.2\t1\n"
        "S2\t118.3\t49.0\t1\n"
        "S2\tNA\t48.8\t0\n"
        "S4\tbad\t47.5\t1\n",
        encoding="utf-8",
    )

    result = run_module_cli("--input", str(input_path), "--out", str(report_path))

    assert result.returncode == 2, result.stderr
    assert report_path.exists()
    assert report_path.with_suffix(".json").exists()
    assert (report_path.parent / "issues" / "duplicate_sample_ids.tsv").exists()

    summary = json.loads(report_path.with_suffix(".json").read_text(encoding="utf-8"))

    assert summary["tool_version"] == read_source_version()
    assert summary["files"][0]["issue_counts"]["duplicate_sample_ids"] == 2
    assert summary["files"][0]["issue_counts"]["non_numeric_values"] == 1


def test_pyproject_declares_console_script_and_single_version_source() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    assert pyproject["project"]["name"] == "phenotype-qc"
    assert pyproject["project"]["scripts"]["phenotype-qc"] == "phenotype_qc:main"
    assert "phenotype_qc" in pyproject["tool"]["setuptools"]["py-modules"]
    assert (
        pyproject["tool"]["setuptools"]["dynamic"]["version"]["attr"]
        == "phenotype_qc_version.__version__"
    )


def test_module_exports_the_single_source_version() -> None:
    version = read_source_version()
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import phenotype_qc, phenotype_qc_version; print(phenotype_qc.__version__); print(phenotype_qc.TOOL_VERSION); print(phenotype_qc_version.__version__)",
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
        env=build_module_env(),
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().splitlines() == [version, version, version]


def test_readme_and_automation_docs_cover_current_user_paths() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    automation_examples = (ROOT / "docs" / "automation_examples.md").read_text(
        encoding="utf-8"
    )
    output_contract = (ROOT / "docs" / "output_contract.md").read_text(
        encoding="utf-8"
    )
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")

    assert "## Current Capabilities" in readme
    assert "## Current Limitations" in readme
    assert ".\\scripts\\setup.ps1" in readme
    assert "phenotype-qc --version" in readme
    assert ".\\scripts\\run_example.ps1" in readme
    assert ".\\scripts\\run_batch_demo.ps1" in readme
    assert ".\\scripts\\release_check.ps1" in readme
    assert "docs/automation_examples.md" in readme

    assert "$LASTEXITCODE" in automation_examples
    assert "ConvertFrom-Json" in automation_examples
    assert "batch_summary.tsv" in automation_examples
    assert "exit code `1`" in automation_examples
    assert "exit code `2`" in automation_examples
    assert "summary.json.files[]" in automation_examples
    assert "summary_schema_version" in automation_examples
    assert "print_summary_status.ps1" in automation_examples

    assert "## Downstream Consumption Examples" in output_contract
    assert "summary.json.files[]" in output_contract
    assert "batch_summary.tsv" in output_contract
    assert "tool_version" in output_contract
    assert "summary_schema_version" in output_contract
    assert "print_summary_status.ps1" in output_contract

    assert "## 0.1.0" in changelog

