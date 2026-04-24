from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_release_docs_cover_current_release_candidate_paths() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    release_notes = (ROOT / "docs" / "release_notes_v0.1.0.md").read_text(
        encoding="utf-8"
    )
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")

    assert "## Support Matrix" in readme
    assert "## Release Checklist" in readme
    assert ".\\scripts\\release_check.ps1" in readme
    assert "Windows + PowerShell" in readme
    assert "Windows and Ubuntu" in readme
    assert "docs/release_notes_v0.1.0.md" in readme

    assert "# Release Notes Draft: v0.1.0" in release_notes
    assert "phenotype-qc" in release_notes
    assert "summary.json" in release_notes
    assert "batch_summary.tsv" in release_notes
    assert "schema example pack" in release_notes
    assert ".\\scripts\\release_check.ps1" in release_notes
    assert "GitHub Actions CI" in release_notes

    assert "## 0.1.0" in changelog
    assert "release-notes draft" in changelog
