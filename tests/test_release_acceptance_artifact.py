"""Exact package and source binding for final release acceptance artifacts."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

pytestmark = [pytest.mark.release, pytest.mark.semantic]
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import prepare_release_acceptance_artifact as prepare  # noqa: E402
import release_artifact_identity as identity  # noqa: E402
import release_gate as gate  # noqa: E402

COMMIT = "a" * 40
VERSION = "1.5.9"
PACKAGE_NAMES = (
    "hpc-client-gui_windows_onedir.zip",
    f"hpc-client-gui-{VERSION}-x86_64.AppImage",
    "hpc-client-gui_macos_arm64.dmg",
    "hpc-client-gui_macos_x86_64.dmg",
)


def _manifest() -> dict:
    return {
        "schema": 1,
        "release": f"v{VERSION}",
        "main_commit": COMMIT,
        "artifacts": [
            {"file": name, "sha256": str(index + 1) * 64}
            for index, name in enumerate(PACKAGE_NAMES)
        ],
    }


def _acceptance(manifest: dict) -> dict:
    package_sha = identity.package_set_identity(manifest)["package_set_sha256"]
    return {
        "verdict": "PASS",
        "mandatory_fail": 0,
        "mandatory_blocked": 0,
        "mandatory_not_evidenced": 0,
        "feature_inventory_pct": 100,
        "settings_inventory_pct": 100,
        "secret_scan": "PASS",
        "open_p0": 0,
        "open_p1": 0,
        "rollback_ready": True,
        "tested_sha256": package_sha,
        "publishing_sha256": package_sha,
        "plugin_registry_freeze": "frozen-registry-identity",
        "plugin_registry_commit": "frozen-registry-identity",
        "evidence": {domain: "PASS" for domain in gate.REQUIRED_EVIDENCE_DOMAINS},
    }


def _candidate_jobs() -> dict:
    names = sorted(prepare.REQUIRED_PACKAGE_JOBS)
    names += [
        "AppImage compatibility (ubuntu)",
        "AppImage compatibility (fedora)",
        "AppImage compatibility (opensuse)",
        "Verify unsigned release inventory",
    ]
    return {"jobs": [{"name": name, "conclusion": "success"} for name in names]}


def _candidate_run(**overrides) -> dict:
    return {
        "id": 123,
        "name": "Release Build",
        "event": "workflow_dispatch",
        "path": ".github/workflows/release.yml@refs/heads/codex/candidate",
        "status": "completed",
        "conclusion": "failure",  # The candidate gate can fail before acceptance is submitted.
        "head_sha": COMMIT,
        **overrides,
    }


def test_release_package_set_fingerprint_is_stable_and_covers_all_platforms():
    manifest = _manifest()
    baseline = identity.package_set_identity(manifest)
    reversed_manifest = dict(manifest, artifacts=list(reversed(manifest["artifacts"])))
    assert identity.package_set_identity(reversed_manifest) == baseline

    changed = json.loads(json.dumps(manifest))
    changed["artifacts"][0]["sha256"] = "f" * 64
    assert identity.package_set_identity(changed)["package_set_sha256"] != baseline["package_set_sha256"]


def test_release_package_set_fingerprint_rejects_missing_duplicate_and_bad_hashes():
    missing = _manifest()
    missing["artifacts"].pop()
    with pytest.raises(ValueError, match="missing required package"):
        identity.package_set_identity(missing)

    duplicate = _manifest()
    duplicate["artifacts"].append(dict(duplicate["artifacts"][0]))
    with pytest.raises(ValueError, match="duplicate artifact names"):
        identity.package_set_identity(duplicate)

    malformed = _manifest()
    malformed["artifacts"][0]["sha256"] = "not-a-hash"
    with pytest.raises(ValueError, match="invalid SHA-256"):
        identity.package_set_identity(malformed)


def test_acceptance_artifact_is_bound_to_candidate_and_package_hashes():
    manifest = _manifest()
    result, errors = prepare.prepare_acceptance_artifact(
        _acceptance(manifest), manifest, _candidate_run(), _candidate_jobs(),
        version=VERSION, commit=COMMIT, candidate_run_id="123", acceptance_run_id="456",
    )
    assert errors == []
    assert result is not None
    assert result["release_version"] == VERSION
    assert result["candidate_commit"] == COMMIT
    assert result["candidate_release_run_id"] == "123"
    assert result["acceptance_workflow_run_id"] == "456"


def test_acceptance_artifact_rejects_hash_commit_and_package_matrix_drift():
    manifest = _manifest()
    wrong_hash = _acceptance(manifest)
    wrong_hash["tested_sha256"] = "0" * 64
    result, errors = prepare.prepare_acceptance_artifact(
        wrong_hash, manifest, _candidate_run(), _candidate_jobs(),
        version=VERSION, commit=COMMIT, candidate_run_id="123", acceptance_run_id="456",
    )
    assert result is None
    assert any("package set" in error for error in errors)

    bad_run = _candidate_run(head_sha="b" * 40)
    result, errors = prepare.prepare_acceptance_artifact(
        _acceptance(manifest), manifest, bad_run, _candidate_jobs(),
        version=VERSION, commit=COMMIT, candidate_run_id="123", acceptance_run_id="456",
    )
    assert result is None
    assert any("run commit" in error for error in errors)

    jobs = _candidate_jobs()
    jobs["jobs"][5]["conclusion"] = "failure"
    result, errors = prepare.prepare_acceptance_artifact(
        _acceptance(manifest), manifest, _candidate_run(), jobs,
        version=VERSION, commit=COMMIT, candidate_run_id="123", acceptance_run_id="456",
    )
    assert result is None
    assert any("AppImage" in error for error in errors)


def test_release_gate_requires_exact_successful_acceptance_workflow_run():
    run = _candidate_run(id=456, conclusion="success")
    jobs = {"jobs": [{
        "name": "Validate and upload exact-candidate acceptance",
        "conclusion": "success",
    }]}
    assert identity.acceptance_workflow_run_violations(
        run, jobs, expected_run_id="456", expected_commit=COMMIT,
    ) == []

    bad_run = dict(run, id=789)
    errors = identity.acceptance_workflow_run_violations(
        bad_run, jobs, expected_run_id="456", expected_commit=COMMIT,
    )
    assert any("run ID" in error for error in errors)

    bad_commit = dict(run, head_sha="b" * 40)
    errors = identity.acceptance_workflow_run_violations(
        bad_commit, jobs, expected_run_id="456", expected_commit=COMMIT,
    )
    assert any("source commit" in error for error in errors)

    errors = identity.acceptance_workflow_run_violations(
        run, {"jobs": []}, expected_run_id="456", expected_commit=COMMIT,
    )
    assert any("did not successfully validate" in error for error in errors)


def test_release_gate_checks_acceptance_against_current_manifest(tmp_path, monkeypatch, capsys):
    manifest = _manifest()
    acceptance = _acceptance(manifest)
    acceptance.update(
        release_version=VERSION, candidate_commit=COMMIT,
        candidate_release_run_id="123", acceptance_workflow_run_id="456",
    )
    manifest_path = tmp_path / "MANIFEST.json"
    acceptance_path = tmp_path / "FINAL_ACCEPTANCE.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    acceptance_path.write_text(json.dumps(acceptance), encoding="utf-8")
    acceptance_run_path = tmp_path / "acceptance-run.json"
    acceptance_jobs_path = tmp_path / "acceptance-jobs.json"
    acceptance_run_path.write_text(json.dumps(_candidate_run(id=456, conclusion="success")), encoding="utf-8")
    acceptance_jobs_path.write_text(json.dumps({"jobs": [{
        "name": "Validate and upload exact-candidate acceptance", "conclusion": "success",
    }]}), encoding="utf-8")

    monkeypatch.setenv("GATE_MACOS_MODE", "unsigned")
    for job in gate.BUILD_JOBS:
        monkeypatch.setenv(f"GATE_RESULT_{job.upper().replace('-', '_')}", "success")
    for job in gate.SIGNED_ONLY_JOBS:
        monkeypatch.setenv(f"GATE_RESULT_{job.upper().replace('-', '_')}", "skipped")
    monkeypatch.setenv("GATE_RESULT_VERIFY_UNSIGNED_RELEASE", "success")
    monkeypatch.setenv("GATE_ACCEPTANCE_RESULT", str(acceptance_path))
    monkeypatch.setenv("GATE_RELEASE_MANIFEST", str(manifest_path))
    monkeypatch.setenv("GATE_RELEASE_VERSION", VERSION)
    monkeypatch.setenv("GATE_RELEASE_COMMIT", COMMIT)
    monkeypatch.setenv("GATE_ACCEPTANCE_RUN_ID", "456")
    monkeypatch.setenv("GATE_CANDIDATE_RUN_ID", "123")
    monkeypatch.setenv("GATE_ACCEPTANCE_RUN", str(acceptance_run_path))
    monkeypatch.setenv("GATE_ACCEPTANCE_RUN_JOBS", str(acceptance_jobs_path))
    assert gate.main([]) == 0
    assert "release gate passed" in capsys.readouterr().out

    monkeypatch.setenv("GATE_PUBLISHING_SHA256", "0" * 64)
    assert gate.main([]) == 1
    assert "publishing SHA-256 override mismatches" in capsys.readouterr().err

    acceptance["acceptance_workflow_run_id"] = "789"
    acceptance_path.write_text(json.dumps(acceptance), encoding="utf-8")
    monkeypatch.delenv("GATE_PUBLISHING_SHA256")
    assert gate.main([]) == 1
    assert "acceptance workflow run ID does not match" in capsys.readouterr().err

    acceptance["acceptance_workflow_run_id"] = "456"
    acceptance["candidate_release_run_id"] = "789"
    acceptance_path.write_text(json.dumps(acceptance), encoding="utf-8")
    assert gate.main([]) == 1
    assert "accepted candidate run ID does not match" in capsys.readouterr().err


def test_workflows_produce_and_download_run_pinned_acceptance_artifact():
    release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    producer = release.split("  submit-final-v2-acceptance:", 1)[1].split("  release-gate:", 1)[0]
    assert "acceptance_run_id" in release
    assert "run-id: ${{ inputs.acceptance_run_id || github.run_id }}" in release
    assert "GATE_RELEASE_MANIFEST: release-metadata/MANIFEST.json" in release
    assert "GATE_RELEASE_COMMIT: ${{ github.sha }}" in release
    assert "workflow_mode" in release and "acceptance" in release
    assert "if: ${{ inputs.workflow_mode == 'acceptance' }}" in producer
    assert "name: final-v2-acceptance-${{ needs.validate-release-version.outputs.version }}" in producer
    assert "run-id: ${{ inputs.candidate_run_id }}" in producer
    assert "scripts/prepare_release_acceptance_artifact.py" in producer
    assert "--acceptance-run-id \"$GITHUB_RUN_ID\"" in producer
    assert "GATE_ACCEPTANCE_RUN_ID: ${{ inputs.acceptance_run_id }}" in release
    assert "GATE_CANDIDATE_RUN_ID: ${{ inputs.candidate_run_id }}" in release
    assert "actions/runs/${ACCEPTANCE_RUN_ID}/jobs" in release
    assert "if: ${{ always() && inputs.workflow_mode == 'candidate' }}" in release
    assert "inputs.workflow_mode == 'candidate' && needs.validate-release-version.result == 'success'" in release
