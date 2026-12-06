from pathlib import Path

import pytest

pytestmark = pytest.mark.reporting

from hpc_gui.services.parity_matrix import Evidence, render_status


def test_parity_report_generation_contains_all_baseline_ids():
    baseline = "| GUI-TEST-001 | P0 |\n| GUI-TEST-002 | P1 |"
    mapping = {item: Evidence("COVERED", "qt", "wx", "test") for item in ("GUI-TEST-001", "GUI-TEST-002")}
    report = render_status(baseline, mapping)
    assert "# V2 Parity Status" in report and report.count("GUI-TEST-") == 2


def test_parity_report_rejects_missing_mapping():
    with pytest.raises(ValueError, match="missing parity mapping"):
        render_status("GUI-TEST-001", {})


def test_parity_report_requires_intentional_change_justification():
    mapping = {"GUI-TEST-001": Evidence("INTENTIONALLY_CHANGED", "qt", "wx", "test")}
    with pytest.raises(ValueError, match="justification"):
        render_status("GUI-TEST-001", mapping)

    mapping["GUI-TEST-001"] = Evidence("INTENTIONALLY_CHANGED", "qt", "wx", "test", "reason")
    assert "test — reason" in render_status("GUI-TEST-001", mapping)


def test_repository_baseline_has_a_complete_status_mapping():
    root = Path(__file__).resolve().parents[1]
    baseline = (root / "docs" / "v2" / "GUI_FEATURE_PARITY_BASELINE.md").read_text(
        encoding="utf-8"
    )
    report = render_status(baseline)
    assert "| GUI-JOBS-005 | COVERED |" in report
    assert "| GUI-JOBS-010 | PARTIAL |" in report
    assert "test_wx_jobs_files_session_replacement.py" in report
    quota_row = next(line for line in report.splitlines() if line.startswith("| GUI-CONN-004 |"))
    assert "NERSC quota commands run" in quota_row
    assert "LUMI, CINECA, and Pawsey adapters remain parse-only" in quota_row
    assert "production allowlist includes NERSC, LUMI, CINECA, and Pawsey" not in quota_row
    status = (root / "docs" / "v2" / "V2_PARITY_STATUS.md").read_text(encoding="utf-8")
    assert status == report
