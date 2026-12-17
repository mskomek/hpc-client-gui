"""Release workflow wiring for the run-pinned acceptance artifact."""

from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = [pytest.mark.release, pytest.mark.semantic]
ROOT = Path(__file__).resolve().parents[1]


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
