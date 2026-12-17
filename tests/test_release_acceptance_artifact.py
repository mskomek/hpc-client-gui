"""Exact package and source binding for final release acceptance artifacts."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

pytestmark = [pytest.mark.release, pytest.mark.semantic]
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import prepare_release_acceptance_artifact as prepare  # noqa: E402
import final_acceptance_schema as schema  # noqa: E402
import release_artifact_identity as identity  # noqa: E402
import release_gate as gate  # noqa: E402
import package_manual_evidence_bundle as evidence_bundle  # noqa: E402

COMMIT = "a" * 40
PRODUCER_COMMIT = "c" * 40
VERSION = "1.5.9"
PACKAGE_NAMES = (
    "hpc-client-gui_windows_onedir.zip",
    f"hpc-client-gui-{VERSION}-x86_64.AppImage",
    "hpc-client-gui_macos_arm64.dmg",
    "hpc-client-gui_macos_x86_64.dmg",
)
PACKAGE_CONTENTS = {name: f"verified-package:{name}".encode() for name in PACKAGE_NAMES}


def _manifest() -> dict:
    return {
        "schema": 1,
        "release": f"v{VERSION}",
        "main_commit": COMMIT,
        "package_input_fingerprint": "b" * 64,
        "artifacts": [
            {"file": name, "sha256": hashlib.sha256(PACKAGE_CONTENTS[name]).hexdigest()}
            for name in PACKAGE_NAMES
        ],
    }


def _manual_acceptance(manifest: dict, evidence_root: Path) -> dict:
    package_map = identity.package_set_identity(manifest)["platform_packages"]
    records = {}
    for platform_name in schema.MANUAL_PLATFORM_KEYS:
        package = package_map[platform_name]
        scenarios = {}
        for scenario_id in schema.MANUAL_SCENARIOS:
            evidence_path = f"evidence/{platform_name}/{scenario_id}.txt"
            evidence_bytes = f"synthetic unit fixture: {platform_name}/{scenario_id}\n".encode()
            target = evidence_root / evidence_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(evidence_bytes)
            refs = [{"path": evidence_path, "sha256": hashlib.sha256(evidence_bytes).hexdigest()}]
            scenarios[scenario_id] = {
                "status": "PASS", "evidence_refs": refs,
                "evidence_sha256": schema.canonical_sha256(refs),
            }
        record = {
            "schema": schema.MANUAL_SCHEMA_ID,
            "result": "PASS",
            "commit": COMMIT,
            "package_input_fingerprint": manifest["package_input_fingerprint"],
            "package_sha256": package["sha256"],
            "tester_id": "synthetic-unit-fixture",
            "tested_at": "2026-12-05T12:00:00+03:00",
            "checks": {name: "PASS" for name in schema.MANUAL_CHECKS},
            "scenarios": scenarios,
        }
        record["record_sha256"] = schema.canonical_sha256(record)
        records[platform_name] = record
    return records


def _manual_acceptance_waivers(manifest: dict) -> dict:
    package_map = identity.package_set_identity(manifest)["platform_packages"]
    waivers = {}
    for platform_name in schema.MACOS_MANUAL_WAIVER_KEYS:
        waiver = {
            "schema": schema.MANUAL_WAIVER_SCHEMA_ID,
            "status": "WAIVED",
            "platform": platform_name,
            "authorized_by": "user",
            "authorization_basis": schema.USER_MACOS_WAIVER_REASON,
            "macos_mode": "unsigned",
            "commit": COMMIT,
            "package_input_fingerprint": manifest["package_input_fingerprint"],
            "package_sha256": package_map[platform_name]["sha256"],
        }
        waiver["record_sha256"] = schema.canonical_sha256(waiver)
        waivers[platform_name] = waiver
    return waivers


def _package_root(tmp_path: Path) -> Path:
    root = tmp_path / "candidate-packages"
    root.mkdir(parents=True)
    for name, contents in PACKAGE_CONTENTS.items():
        (root / name).write_bytes(contents)
    return root


def _acceptance(manifest: dict, evidence_root: Path) -> dict:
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
        "manual_acceptance": _manual_acceptance(manifest, evidence_root),
        "manual_acceptance_waivers": _manual_acceptance_waivers(manifest),
    }


def _candidate_jobs() -> dict:
    names = list(schema.REQUIRED_PACKAGE_JOBS) + [
        "AppImage compatibility (ubuntu)",
        "AppImage compatibility (fedora)",
        "AppImage compatibility (opensuse)",
        "Verify unsigned release inventory",
    ]
    jobs = [{"name": name, "conclusion": "success"} for name in names]
    jobs.append({"name": "Verify signed macOS candidate artifacts", "conclusion": "skipped"})
    return {"jobs": jobs}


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


def _manual_evidence_run(**overrides) -> dict:
    return {
        "id": 789,
        "name": "Manual V2 Evidence Bundle",
        "event": "workflow_dispatch",
        "path": ".github/workflows/manual-v2-evidence.yml@refs/heads/main",
        "status": "completed",
        "conclusion": "success",
        "head_branch": "main",
        "head_sha": PRODUCER_COMMIT,
        **overrides,
    }


def _prepare(result, manifest, tmp_path, *, run=None, jobs=None, evidence_run=None,
             default_branch="main", **overrides):
    source_root = tmp_path / "manual-evidence"
    evidence_root = tmp_path / "manual-evidence-bundle"
    evidence_bundle.create_bundle(
        source_root, evidence_root, version=VERSION,
        source_commit=COMMIT, producer_commit=PRODUCER_COMMIT,
    )
    return prepare.prepare_acceptance_artifact(
        result, manifest, run or _candidate_run(), jobs or _candidate_jobs(),
        evidence_run or _manual_evidence_run(),
        version=VERSION, commit=COMMIT, candidate_run_id="123",
        manual_evidence_run_id="789",
        acceptance_run_id="456", package_root=_package_root(tmp_path),
        evidence_root=evidence_root,
        current_package_input_fingerprint=manifest["package_input_fingerprint"],
        macos_mode="unsigned", submitted_by="synthetic-unit-fixture",
        default_branch=default_branch, **overrides,
    )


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


def test_acceptance_artifact_is_bound_to_candidate_and_package_hashes(tmp_path):
    manifest = _manifest()
    result, errors = _prepare(
        _acceptance(manifest, tmp_path / "manual-evidence"), manifest, tmp_path
    )
    assert errors == []
    assert result is not None
    assert result["release_version"] == VERSION
    assert result["candidate_commit"] == COMMIT
    assert result["candidate_release_run_id"] == "123"
    assert result["manual_evidence_run_id"] == "789"
    assert result["manual_evidence_bundle"]["source_commit"] == COMMIT
    assert result["acceptance_workflow_run_id"] == "456"
    assert result["package_input_fingerprint"] == manifest["package_input_fingerprint"]
    assert set(result["platform_packages"]) == set(schema.PLATFORM_KEYS)
    assert set(result["manual_acceptance"]) == set(schema.MANUAL_PLATFORM_KEYS)
    assert set(result["manual_acceptance_waivers"]) == set(schema.MACOS_MANUAL_WAIVER_KEYS)
    assert result["automated_test_evidence"]["candidate_run_id"] == "123"
    assert schema.validate_final_acceptance_schema(result) == []


def test_acceptance_artifact_rejects_hash_commit_and_package_matrix_drift(tmp_path):
    manifest = _manifest()
    wrong_hash = _acceptance(manifest, tmp_path / "hash" / "manual-evidence")
    wrong_hash["tested_sha256"] = "0" * 64
    result, errors = _prepare(wrong_hash, manifest, tmp_path / "hash")
    assert result is None
    assert any("package set" in error for error in errors)

    bad_run = _candidate_run(head_sha="b" * 40)
    result, errors = _prepare(
        _acceptance(manifest, tmp_path / "run" / "manual-evidence"),
        manifest, tmp_path / "run", run=bad_run,
    )
    assert result is None
    assert any("run commit" in error for error in errors)

    jobs = _candidate_jobs()
    next(job for job in jobs["jobs"] if job["name"] == "AppImage compatibility (ubuntu)")["conclusion"] = "failure"
    result, errors = _prepare(
        _acceptance(manifest, tmp_path / "jobs" / "manual-evidence"),
        manifest, tmp_path / "jobs", jobs=jobs,
    )
    assert result is None
    assert any("AppImage" in error for error in errors)


def test_acceptance_artifact_fails_closed_without_manual_records_or_matching_bytes(tmp_path):
    manifest = _manifest()
    missing_manual = _acceptance(manifest, tmp_path / "manual" / "manual-evidence")
    del missing_manual["manual_acceptance"]
    result, errors = _prepare(missing_manual, manifest, tmp_path / "manual")
    assert result is None
    assert any("manual_acceptance" in error for error in errors)

    missing_waivers = _acceptance(manifest, tmp_path / "waivers" / "manual-evidence")
    del missing_waivers["manual_acceptance_waivers"]
    result, errors = _prepare(missing_waivers, manifest, tmp_path / "waivers")
    assert result is None
    assert any("manual_acceptance_waivers" in error for error in errors)

    package_root = _package_root(tmp_path / "bytes")
    (package_root / PACKAGE_NAMES[0]).write_bytes(b"different candidate bytes")
    evidence_root = tmp_path / "bytes" / "manual-evidence"
    acceptance = _acceptance(manifest, evidence_root)
    evidence_bundle.create_bundle(
        evidence_root, tmp_path / "bytes" / "manual-evidence-bundle",
        version=VERSION, source_commit=COMMIT, producer_commit=PRODUCER_COMMIT,
    )
    result, errors = prepare.prepare_acceptance_artifact(
        acceptance,
        manifest, _candidate_run(), _candidate_jobs(), _manual_evidence_run(),
        version=VERSION, commit=COMMIT, candidate_run_id="123", acceptance_run_id="456",
        package_root=package_root,
        manual_evidence_run_id="789",
        evidence_root=tmp_path / "bytes" / "manual-evidence-bundle",
        current_package_input_fingerprint="b" * 64,
        macos_mode="unsigned", submitted_by="synthetic-unit-fixture", default_branch="main",
    )
    assert result is None
    assert any("package SHA-256" in error for error in errors)


def test_acceptance_artifact_rejects_tampered_manual_evidence_digest(tmp_path):
    manifest = _manifest()
    acceptance = _acceptance(manifest, tmp_path / "manual-evidence")
    acceptance["manual_acceptance"]["windows"]["scenarios"]["M01"]["evidence_refs"][0]["sha256"] = "e" * 64
    result, errors = _prepare(acceptance, manifest, tmp_path)
    assert result is None
    assert any("manual evidence digest mismatch" in error for error in errors)


def test_acceptance_artifact_rejects_invalid_or_misbound_macos_waivers(tmp_path):
    manifest = _manifest()
    acceptance = _acceptance(manifest, tmp_path / "manual-evidence")
    acceptance["manual_acceptance_waivers"]["macos_arm64"]["macos_mode"] = "signed"
    result, errors = _prepare(acceptance, manifest, tmp_path)
    assert result is None
    assert any("only valid for unsigned mode" in error for error in errors)

    acceptance = _acceptance(manifest, tmp_path / "wrong-package" / "manual-evidence")
    acceptance["manual_acceptance_waivers"]["macos_x86_64"]["package_sha256"] = "f" * 64
    result, errors = _prepare(acceptance, manifest, tmp_path / "wrong-package")
    assert result is None
    assert any("waiver package SHA-256 mismatch" in error for error in errors)


def test_macos_manual_waiver_does_not_skip_automated_package_jobs(tmp_path):
    manifest = _manifest()
    jobs = _candidate_jobs()
    next(job for job in jobs["jobs"] if job["name"] == "macOS arm64 artifacts")["conclusion"] = "failure"
    result, errors = _prepare(
        _acceptance(manifest, tmp_path / "manual-evidence"), manifest, tmp_path,
        jobs=jobs,
    )
    assert result is None
    assert any("macOS arm64 artifacts" in error for error in errors)


def test_acceptance_artifact_requires_successful_default_branch_evidence_workflow(tmp_path):
    manifest = _manifest()
    bad_run = _manual_evidence_run(head_branch="untrusted-branch")
    result, errors = _prepare(
        _acceptance(manifest, tmp_path / "manual-evidence"), manifest, tmp_path,
        evidence_run=bad_run,
    )
    assert result is None
    assert any("default branch" in error for error in errors)


def test_acceptance_artifact_rejects_bundle_bytes_changed_after_indexing(tmp_path):
    manifest = _manifest()
    _acceptance(manifest, tmp_path / "manual-evidence")
    source_root = tmp_path / "manual-evidence"
    evidence_root = tmp_path / "manual-evidence-bundle"
    evidence_bundle.create_bundle(
        source_root, evidence_root, version=VERSION,
        source_commit=COMMIT, producer_commit=PRODUCER_COMMIT,
    )
    target = evidence_root / "evidence/windows/M01.txt"
    target.write_text("changed after packaging\n", encoding="utf-8")
    result, errors = prepare.prepare_acceptance_artifact(
        _acceptance(manifest, source_root), manifest, _candidate_run(), _candidate_jobs(),
        _manual_evidence_run(),
        version=VERSION, commit=COMMIT, candidate_run_id="123",
        manual_evidence_run_id="789", acceptance_run_id="456",
        package_root=_package_root(tmp_path), evidence_root=evidence_root,
        current_package_input_fingerprint=manifest["package_input_fingerprint"],
        macos_mode="unsigned", submitted_by="synthetic-unit-fixture", default_branch="main",
    )
    assert result is None
    assert any("bundle SHA-256 mismatch" in error for error in errors)


def test_acceptance_artifact_hashes_referenced_manual_evidence_bytes(tmp_path):
    manifest = _manifest()
    evidence_root = tmp_path / "manual-evidence"
    acceptance = _acceptance(manifest, evidence_root)
    (evidence_root / "evidence/windows/M01.txt").write_bytes(
        b"changed after the tester recorded its digest"
    )

    result, errors = _prepare(acceptance, manifest, tmp_path)

    assert result is None
    assert any("manual evidence file SHA-256 mismatch" in error for error in errors)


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
    acceptance, errors = _prepare(
        _acceptance(manifest, tmp_path / "packages" / "manual-evidence"),
        manifest, tmp_path / "packages",
    )
    assert not errors and acceptance is not None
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
    assert "--package-root candidate-packages" in producer
    assert "--submitted-by \"$GITHUB_ACTOR\"" in producer
    assert "package SHA-256 does not match manifest" in (ROOT / "scripts" / "release_artifact_identity.py").read_text(encoding="utf-8")
    assert "package_input_fingerprint" in (ROOT / "scripts" / "generate_release_manifest.py").read_text(encoding="utf-8")
    assert "GATE_ACCEPTANCE_RUN_ID: ${{ inputs.acceptance_run_id }}" in release
    assert "GATE_CANDIDATE_RUN_ID: ${{ inputs.candidate_run_id }}" in release
    assert "actions/runs/${ACCEPTANCE_RUN_ID}/jobs" in release
    assert "if: ${{ always() && inputs.workflow_mode == 'candidate' }}" in release
    assert "inputs.workflow_mode == 'candidate' && needs.validate-release-version.result == 'success'" in release


def test_acceptance_downloads_stay_outside_the_source_checkout():
    """Downloaded candidate files must not count as uncommitted package inputs."""
    release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    producer = release.split("  submit-final-v2-acceptance:", 1)[1].split("  release-gate:", 1)[0]
    checkout = producer.split("actions/checkout@", 1)[1].split("- uses:", 1)[0]
    assert "path: source" in checkout
    assert "python source/scripts/prepare_release_acceptance_artifact.py" in producer
    for download_path in ("candidate-metadata", "candidate-packages/", "manual-evidence"):
        assert f"path: {download_path}" in producer
        assert f"path: source/{download_path}" not in producer


def test_gate_and_publish_use_the_accepted_candidate_bytes():
    """Builds are not byte-reproducible: publish the exact accepted candidate."""
    release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    gate = release.split("  release-gate:", 1)[1].split("  publish-release:", 1)[0]
    publish = release.split("  publish-release:", 1)[1]
    pinned = "run-id: ${{ inputs.candidate_run_id || github.run_id }}"
    manifest_step = gate.split("Download the accepted candidate's release package manifest", 1)[1]
    assert pinned in manifest_step.split("- name:", 1)[0]
    for step in (
        "Download Windows artifacts",
        "Download Linux artifacts",
        "Download Mac arm64 artifacts for the selected mode",
        "Download Mac x86_64 artifacts for the selected mode",
        "Download release metadata",
    ):
        block = publish.split(f"- name: {step}", 1)[1].split("- name:", 1)[0]
        assert pinned in block, step
    assert "actions: read" in publish.split("permissions:", 1)[1].split("steps:", 1)[0]
