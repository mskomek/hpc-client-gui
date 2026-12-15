"""Human-only manual acceptance recorder and unsigned waiver coverage."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import final_acceptance_schema as schema  # noqa: E402
import record_manual_acceptance as recorder  # noqa: E402
import test_release_acceptance_artifact as fixture  # noqa: E402


def _manual_inputs(evidence_name: str = "M01.png", *, fail: str | None = None) -> list[str]:
    answers = []
    for scenario_id in schema.MANUAL_SCENARIOS:
        answers.extend(["FAIL" if scenario_id == fail else "PASS", evidence_name])
    answers.extend(["PASS"] * len(schema.MANUAL_CHECKS))
    answers.append(recorder.CONFIRMATION_PHRASE)
    return answers


def _record(tmp_path: Path, answers: list[str]) -> tuple[dict, Path]:
    package = tmp_path / "candidate.zip"
    package.write_bytes(fixture.PACKAGE_CONTENTS[fixture.PACKAGE_NAMES[0]])
    evidence = tmp_path / "captured"
    evidence.mkdir()
    (evidence / "M01.png").write_bytes(b"redacted screenshot")
    output = tmp_path / "manual-evidence"
    values = iter(answers)
    record = recorder.record_manual_acceptance(
        version="2.0.0", platform="windows", package=package,
        commit="a" * 40, package_input_fingerprint="b" * 64,
        tester_id="human-tester", evidence_dir=evidence,
        output_root=output, input_fn=lambda _prompt: next(values),
        print_fn=lambda _message: None,
        now=datetime(2026, 12, 15, 9, 0, tzinfo=timezone.utc),
    )
    return record, output


def test_recorder_creates_schema_valid_platform_record(tmp_path):
    manifest = fixture._manifest()
    record, evidence_root = _record(tmp_path, _manual_inputs())
    acceptance = fixture._acceptance(manifest, evidence_root)
    acceptance["manual_acceptance"]["windows"] = record
    result, errors = fixture._prepare(acceptance, manifest, tmp_path)
    assert errors == []
    assert result is not None
    assert schema.validate_final_acceptance_schema(result) == []


def test_recorder_failures_never_become_pass(tmp_path):
    record, _ = _record(tmp_path, _manual_inputs(fail="M04"))
    assert record["result"] == "FAIL"
    assert record["scenarios"]["M04"]["status"] == "FAIL"


def test_missing_confirmation_phrase_writes_nothing(tmp_path):
    answers = _manual_inputs()
    answers[-1] = "I did not perform these tests"
    with pytest.raises(recorder.ConfirmationError):
        _record(tmp_path, answers)
    assert not (tmp_path / "manual-evidence").exists()


def test_unsafe_evidence_path_is_rejected(tmp_path):
    answers = _manual_inputs(evidence_name="../outside.png")
    with pytest.raises(ValueError, match="unsafe evidence path"):
        _record(tmp_path, answers)
    assert not (tmp_path / "manual-evidence").exists()
