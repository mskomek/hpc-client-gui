"""The manual evidence bundle has a real, identity-bound producer."""

from pathlib import Path

import pytest

pytestmark = [pytest.mark.release, pytest.mark.semantic]
ROOT = Path(__file__).resolve().parents[1]


def test_manual_evidence_producer_is_read_only_and_binds_version_and_source():
    workflow = (ROOT / ".github/workflows/manual-v2-evidence.yml").read_text(encoding="utf-8")
    assert "name: Manual V2 Evidence Bundle" in workflow
    assert "contents: read" in workflow
    assert "contents: write" not in workflow
    assert "github.event.repository.default_branch" in workflow
    assert "source_commit must be a full Git SHA" in workflow
    assert "release-acceptance/v${RELEASE_VERSION}/manual-evidence" in workflow
    assert "package_manual_evidence_bundle.py" in workflow
    assert "--allowed-root evidence-source" in workflow
    assert "final-v2-manual-evidence-${{ steps.validate.outputs.version }}" in workflow
    assert "if-no-files-found: error" in workflow
    assert "docs/v2/manual-results" not in workflow


def test_acceptance_downloads_and_validates_the_selected_producer_run():
    workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    assert 'gh api "repos/${GITHUB_REPOSITORY}/actions/runs/${MANUAL_EVIDENCE_RUN_ID}"' in workflow
    assert "--manual-evidence-run manual-evidence-run.json" in workflow
    assert "--manual-evidence-run-id \"$MANUAL_EVIDENCE_RUN_ID\"" in workflow
    assert "--default-branch \"$DEFAULT_BRANCH\"" in workflow
