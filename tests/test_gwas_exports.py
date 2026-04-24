from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def infer_reports_root(args: tuple[str, ...]) -> str | None:
    output_flags = {
        "--out",
        "--report-out",
        "--summary-out",
        "--detail-dir",
        "--out-dir",
        "--gwas-out-dir",
    }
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


def read_text_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").strip().splitlines()


def test_emmax_exports_one_file_per_trait_and_defaults_ids_to_sample_id(
    tmp_path: Path,
) -> None:
    input_path = tmp_path / "emmax.tsv"
    tfam_path = tmp_path / "cohort.tfam"
    reports_root = tmp_path / "reports"
    output_root = reports_root / "pytest" / tmp_path.name / "emmax"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"
    gwas_out_dir = output_root / "gwas_exports"

    input_path.write_text(
        "sample_id\tPH\tEH\tage\n"
        "S1\t1.5\t3.1\t10\n"
        "S2\t\t4.2\t20\n"
        "S3\t2.5\t5.3\t30\n",
        encoding="utf-8",
    )
    tfam_path.write_text(
        "FAM2\tS2\t0\t0\t0\t-9\n"
        "FAM1\tS1\t0\t0\t0\t-9\n"
        "FAM3\tS3\t0\t0\t0\t-9\n",
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
        "--gwas-format",
        "emmax",
        "--gwas-trait",
        "PH",
        "--gwas-trait",
        "EH",
        "--gwas-covariate",
        "age",
        "--gwas-genotype-order",
        str(tfam_path),
        "--gwas-out-dir",
        str(gwas_out_dir),
    )

    assert result.returncode == 2, result.stderr

    pheno_ph = gwas_out_dir / "emmax" / "phenotypes" / "ph.pheno.tsv"
    pheno_eh = gwas_out_dir / "emmax" / "phenotypes" / "eh.pheno.tsv"
    covariates = gwas_out_dir / "emmax" / "covariates.tsv"
    manifest = json.loads((gwas_out_dir / "manifest.json").read_text(encoding="utf-8"))

    assert read_text_lines(pheno_ph) == [
        "S2\tS2\tNA",
        "S1\tS1\t1.5",
        "S3\tS3\t2.5",
    ]
    assert read_text_lines(pheno_eh) == [
        "S2\tS2\t4.2",
        "S1\tS1\t3.1",
        "S3\tS3\t5.3",
    ]
    assert read_text_lines(covariates) == [
        "S2\tS2\t20",
        "S1\tS1\t10",
        "S3\tS3\t30",
    ]
    assert manifest["selected_formats"] == ["emmax"]
    assert manifest["fid_behavior"] == "default_sample_id"
    assert manifest["iid_behavior"] == "default_sample_id"
    assert manifest["output_files"][0]["path"].startswith("pytest/")
    assert manifest["missing_values_by_trait"]["PH"] == 1


def test_gcta_exports_no_header_multi_trait_file_and_supports_missing_tokens(
    tmp_path: Path,
) -> None:
    input_path = tmp_path / "gcta.tsv"
    reports_root = tmp_path / "reports"
    output_root = reports_root / "pytest" / tmp_path.name / "gcta"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"
    gwas_out_dir = output_root / "gwas_exports"

    input_path.write_text(
        "sample_id\tPH\tEH\tage\tsex\n"
        "S1\t1.5\t3.1\t10\t0\n"
        "S2\t\t4.2\t20\t1\n"
        "S3\t2.5\t5.3\t30\t1\n",
        encoding="utf-8",
    )

    for missing_token in ("NA", "-9"):
        case_out_dir = gwas_out_dir / missing_token.lower()
        result = run_cli(
            "--input",
            str(input_path),
            "--report-out",
            str(report_path),
            "--summary-out",
            str(summary_path),
            "--detail-dir",
            str(detail_dir),
            "--gwas-format",
            "gcta",
            "--gwas-trait",
            "PH",
            "--gwas-trait",
            "EH",
            "--gwas-covariate",
            "age",
            "--gcta-covar",
            "sex",
            "--gcta-missing-token",
            missing_token,
            "--gwas-out-dir",
            str(case_out_dir),
        )

        assert result.returncode == 2, result.stderr

        phenotypes = case_out_dir / "gcta" / "phenotypes.tsv"
        qcovar = case_out_dir / "gcta" / "qcovar.tsv"
        covar = case_out_dir / "gcta" / "covar.tsv"
        manifest = json.loads((case_out_dir / "manifest.json").read_text(encoding="utf-8"))

        assert read_text_lines(phenotypes) == [
            f"S1\tS1\t1.5\t3.1",
            f"S2\tS2\t{missing_token}\t4.2",
            f"S3\tS3\t2.5\t5.3",
        ]
        assert read_text_lines(qcovar) == [
            "S1\tS1\t10",
            "S2\tS2\t20",
            "S3\tS3\t30",
        ]
        assert read_text_lines(covar) == [
            "S1\tS1\t0",
            "S2\tS2\t1",
            "S3\tS3\t1",
        ]
        assert manifest["selected_formats"] == ["gcta"]
        assert manifest["gcta_missing_token"] == missing_token
        assert manifest["trait_column_indices"] == {"PH": 1, "EH": 2}


def test_mixed_emmax_and_gcta_exports_keep_format_specific_missing_tokens(
    tmp_path: Path,
) -> None:
    input_path = tmp_path / "mixed.tsv"
    reports_root = tmp_path / "reports"
    output_root = reports_root / "pytest" / tmp_path.name / "mixed"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"
    gwas_out_dir = output_root / "gwas_exports"

    input_path.write_text(
        "sample_id\tPH\n"
        "S1\t1.5\n"
        "S2\t\n"
        "S3\t2.5\n",
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
        "--gwas-format",
        "emmax",
        "--gwas-format",
        "gcta",
        "--gwas-trait",
        "PH",
        "--gcta-missing-token",
        "-9",
        "--gwas-out-dir",
        str(gwas_out_dir),
    )

    assert result.returncode == 2, result.stderr
    assert read_text_lines(gwas_out_dir / "emmax" / "phenotypes" / "ph.pheno.tsv") == [
        "S1\tS1\t1.5",
        "S2\tS2\tNA",
        "S3\tS3\t2.5",
    ]
    assert read_text_lines(gwas_out_dir / "gcta" / "phenotypes.tsv") == [
        "S1\tS1\t1.5",
        "S2\tS2\t-9",
        "S3\tS3\t2.5",
    ]


def test_tfam_order_alignment_uses_explicit_iid_column_when_sample_id_differs(
    tmp_path: Path,
) -> None:
    input_path = tmp_path / "iid-alignment.tsv"
    schema_path = tmp_path / "iid-alignment-schema.json"
    tfam_path = tmp_path / "cohort.tfam"
    reports_root = tmp_path / "reports"
    output_root = reports_root / "pytest" / tmp_path.name / "iid-alignment"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"
    gwas_out_dir = output_root / "gwas_exports"

    input_path.write_text(
        "sample_label\tfamily_id\tindividual_id\tPH\n"
        "Label-A\tFAM1\tIID1\t1.5\n"
        "Label-B\tFAM2\tIID2\t2.5\n",
        encoding="utf-8",
    )
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_label",
                "column_rules": {
                    "sample_label": {"required": True},
                    "family_id": {"required": True, "numeric": False},
                    "individual_id": {"required": True, "numeric": False},
                    "PH": {"required": True, "numeric": True},
                },
            }
        ),
        encoding="utf-8",
    )
    tfam_path.write_text(
        "FAM2\tIID2\t0\t0\t0\t-9\n"
        "FAM1\tIID1\t0\t0\t0\t-9\n",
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
        "--gwas-format",
        "gcta",
        "--gwas-trait",
        "PH",
        "--gwas-sample-id-column",
        "sample_label",
        "--gwas-fid-column",
        "family_id",
        "--gwas-iid-column",
        "individual_id",
        "--gwas-genotype-order",
        str(tfam_path),
        "--gwas-out-dir",
        str(gwas_out_dir),
    )

    assert result.returncode == 0, result.stderr

    phenotypes = gwas_out_dir / "gcta" / "phenotypes.tsv"
    sample_audit = gwas_out_dir / "sample_audit.tsv"
    manifest = json.loads((gwas_out_dir / "manifest.json").read_text(encoding="utf-8"))

    assert read_text_lines(phenotypes) == [
        "FAM2\tIID2\t2.5",
        "FAM1\tIID1\t1.5",
    ]
    assert read_text_lines(sample_audit) == [
        "sample_id\torder_index\tstatus\treason",
        "Label-B\t1\texported\tmatched_genotype_order",
        "Label-A\t2\texported\tmatched_genotype_order",
    ]
    assert manifest["included_samples"] == ["Label-B", "Label-A"]
    assert manifest["dropped_samples"] == []
    assert manifest["samples_in_phenotype_not_in_order"] == []
    assert manifest["samples_in_order_not_in_phenotype"] == []


def test_gemma_exports_bimbam_phenotypes_with_iid_order_alignment(
    tmp_path: Path,
) -> None:
    input_path = tmp_path / "gemma.tsv"
    schema_path = tmp_path / "gemma-schema.json"
    tfam_path = tmp_path / "cohort.tfam"
    reports_root = tmp_path / "reports"
    output_root = reports_root / "pytest" / tmp_path.name / "gemma"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"
    gwas_out_dir = output_root / "gwas_exports"

    input_path.write_text(
        "sample_label\tfamily_id\tindividual_id\tPH\tEH\n"
        "Label-A\tFAM1\tIID1\t1.5\t3.1\n"
        "Label-B\tFAM2\tIID2\t2.5\t\n"
        "Label-C\tFAM3\tIID3\t3.5\t5.1\n",
        encoding="utf-8",
    )
    schema_path.write_text(
        json.dumps(
            {
                "id_column": "sample_label",
                "column_rules": {
                    "sample_label": {"required": True},
                    "family_id": {"required": True, "numeric": False},
                    "individual_id": {"required": True, "numeric": False},
                    "PH": {"required": True, "numeric": True},
                    "EH": {"required": False, "numeric": True},
                },
            }
        ),
        encoding="utf-8",
    )
    tfam_path.write_text(
        "FAM2\tIID2\t0\t0\t0\t-9\n"
        "FAM4\tIID4\t0\t0\t0\t-9\n"
        "FAM1\tIID1\t0\t0\t0\t-9\n",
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
        "--gwas-format",
        "gemma",
        "--gwas-trait",
        "PH",
        "--gwas-trait",
        "EH",
        "--gwas-sample-id-column",
        "sample_label",
        "--gwas-fid-column",
        "family_id",
        "--gwas-iid-column",
        "individual_id",
        "--gwas-genotype-order",
        str(tfam_path),
        "--gwas-out-dir",
        str(gwas_out_dir),
    )

    assert result.returncode == 2, result.stderr

    phenotypes = gwas_out_dir / "gemma" / "phenotypes.tsv"
    sample_audit = gwas_out_dir / "sample_audit.tsv"
    manifest = json.loads((gwas_out_dir / "manifest.json").read_text(encoding="utf-8"))

    assert read_text_lines(phenotypes) == [
        "2.5\tNA",
        "NA\tNA",
        "1.5\t3.1",
    ]
    assert phenotypes.resolve().relative_to(reports_root.resolve())
    assert read_text_lines(sample_audit) == [
        "sample_id\torder_index\tstatus\treason",
        "Label-B\t1\texported\tmatched_genotype_order",
        "IID4\t2\texported\tmissing_from_phenotype",
        "Label-A\t3\texported\tmatched_genotype_order",
        "Label-C\t\tdropped\tmissing_from_genotype_order",
    ]
    assert manifest["selected_formats"] == ["gemma"]
    assert manifest["selected_traits"] == ["PH", "EH"]
    assert manifest["genotype_order_file"] == str(tfam_path)
    assert manifest["included_sample_count"] == 3
    assert manifest["included_samples"] == ["Label-B", "IID4", "Label-A"]
    assert manifest["samples_in_phenotype_not_in_order"] == ["Label-C"]
    assert manifest["samples_in_order_not_in_phenotype"] == ["IID4"]
    assert manifest["missing_values_by_trait"] == {"PH": 1, "EH": 2}
    assert manifest["trait_column_indices"] == {"PH": 1, "EH": 2}
    assert {
        "format": "gemma",
        "kind": "phenotype",
        "trait": None,
        "path": "pytest/" + tmp_path.name + "/gemma/gwas_exports/gemma/phenotypes.tsv",
        "row_count": 3,
    } in manifest["output_files"]


def test_rmvp_exports_wide_tables_and_records_order_audit(tmp_path: Path) -> None:
    input_path = tmp_path / "rmvp.tsv"
    order_path = tmp_path / "genotype_order.txt"
    reports_root = tmp_path / "reports"
    output_root = reports_root / "pytest" / tmp_path.name / "rmvp"
    report_path = output_root / "report.md"
    summary_path = output_root / "summary.json"
    detail_dir = output_root / "issues"
    gwas_out_dir = output_root / "gwas_exports"

    input_path.write_text(
        "sample_id\tPH\tEH\tage\n"
        "S1\t1.5\t3.1\t10\n"
        "S2\t2.5\t4.2\t20\n",
        encoding="utf-8",
    )
    order_path.write_text("S2\nS3\nS1\n", encoding="utf-8")

    result = run_cli(
        "--input",
        str(input_path),
        "--report-out",
        str(report_path),
        "--summary-out",
        str(summary_path),
        "--detail-dir",
        str(detail_dir),
        "--gwas-format",
        "rmvp",
        "--gwas-trait",
        "PH",
        "--gwas-trait",
        "EH",
        "--gwas-covariate",
        "age",
        "--gwas-genotype-order",
        str(order_path),
        "--gwas-out-dir",
        str(gwas_out_dir),
    )

    assert result.returncode == 0, result.stderr

    phenotypes = gwas_out_dir / "rmvp" / "phenotypes.tsv"
    covariates = gwas_out_dir / "rmvp" / "covariates.tsv"
    sample_audit = gwas_out_dir / "sample_audit.tsv"
    manifest = json.loads((gwas_out_dir / "manifest.json").read_text(encoding="utf-8"))

    assert read_text_lines(phenotypes) == [
        "taxa\tPH\tEH",
        "S2\t2.5\t4.2",
        "S3\tNA\tNA",
        "S1\t1.5\t3.1",
    ]
    assert read_text_lines(covariates) == [
        "taxa\tage",
        "S2\t20",
        "S3\tNA",
        "S1\t10",
    ]
    assert "sample_id\torder_index\tstatus\treason" in sample_audit.read_text(encoding="utf-8")
    assert manifest["samples_in_phenotype_not_in_order"] == []
    assert manifest["samples_in_order_not_in_phenotype"] == ["S3"]
    assert manifest["included_sample_count"] == 3
    assert manifest["output_files"][-1]["path"].startswith("pytest/")


def test_gwas_export_rejects_duplicate_sample_ids(tmp_path: Path) -> None:
    input_path = tmp_path / "duplicates.tsv"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "duplicates" / "report.md"

    input_path.write_text(
        "sample_id\tPH\n"
        "S1\t1.5\n"
        "S1\t2.5\n",
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--report-out",
        str(report_path),
        "--gwas-format",
        "emmax",
        "--gwas-trait",
        "PH",
    )

    assert result.returncode == 1
    assert "Duplicate sample IDs are not allowed for GWAS export" in result.stderr


def test_gwas_export_rejects_duplicate_fid_iid_pairs(tmp_path: Path) -> None:
    input_path = tmp_path / "duplicate_pairs.tsv"
    report_path = tmp_path / "reports" / "pytest" / tmp_path.name / "duplicate-pairs" / "report.md"

    input_path.write_text(
        "sample_id\tfamily_id\tindividual_id\tPH\n"
        "S1\tF1\tI1\t1.5\n"
        "S2\tF1\tI1\t2.5\n",
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--report-out",
        str(report_path),
        "--gwas-format",
        "gcta",
        "--gwas-trait",
        "PH",
        "--gwas-fid-column",
        "family_id",
        "--gwas-iid-column",
        "individual_id",
    )

    assert result.returncode == 1
    assert "Duplicate FID/IID pairs are not allowed for GCTA export" in result.stderr


def test_gwas_export_paths_must_stay_under_reports_root(tmp_path: Path) -> None:
    input_path = tmp_path / "safe.tsv"
    reports_root = tmp_path / "custom-reports"
    report_path = reports_root / "pytest" / tmp_path.name / "safe" / "report.md"

    input_path.write_text(
        "sample_id\tPH\n"
        "S1\t1.5\n",
        encoding="utf-8",
    )

    result = run_cli(
        "--input",
        str(input_path),
        "--reports-root",
        str(reports_root),
        "--report-out",
        str(report_path),
        "--gwas-format",
        "emmax",
        "--gwas-trait",
        "PH",
        "--gwas-out-dir",
        str(tmp_path / "outside-gwas"),
    )

    assert result.returncode == 1
    assert "Output path must stay under" in result.stderr
