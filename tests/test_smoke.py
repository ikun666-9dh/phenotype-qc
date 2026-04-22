from __future__ import annotations

import os
import json
import subprocess
import sys
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ROOT / "src" / "phenotype_qc.py"), *args],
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
    return subprocess.run(
        [sys.executable, "-m", "phenotype_qc", *args],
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
    report_path = ROOT / "reports" / "pytest" / tmp_path.name / "report.md"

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
    report_path = ROOT / "reports" / "pytest" / tmp_path.name / "module-report.md"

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
