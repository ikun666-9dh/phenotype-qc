from __future__ import annotations

import json
import subprocess
import sys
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
