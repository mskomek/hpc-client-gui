"""The manual-evidence producer packages inert bytes with verifiable identity."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

pytestmark = [pytest.mark.release, pytest.mark.semantic]
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import final_acceptance_schema as schema  # noqa: E402
import package_manual_evidence_bundle as bundle  # noqa: E402

SOURCE_COMMIT = "a" * 40
PRODUCER_COMMIT = "b" * 40


def test_bundle_copies_regular_files_and_records_hashes(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    evidence = source / "screenshots" / "launch.txt"
    evidence.parent.mkdir()
    evidence.write_bytes(b"synthetic unit evidence\n")
    output = tmp_path / "bundle"

    manifest = bundle.create_bundle(
        source, output, version="1.2.3", source_commit=SOURCE_COMMIT,
        producer_commit=PRODUCER_COMMIT,
    )

    copied = output / "screenshots" / "launch.txt"
    assert copied.read_bytes() == evidence.read_bytes()
    assert manifest["files"] == [{
        "path": "screenshots/launch.txt",
        "sha256": hashlib.sha256(evidence.read_bytes()).hexdigest(),
        "size_bytes": len(evidence.read_bytes()),
    }]
    assert schema.manual_evidence_bundle_violations(
        output, version="1.2.3", producer_commit=PRODUCER_COMMIT,
    ) == []


def test_bundle_rejects_empty_source_invalid_version_and_nonempty_output(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    with pytest.raises(ValueError, match="at least one file"):
        bundle.create_bundle(
            source, tmp_path / "empty", version="1.2.3",
            source_commit=SOURCE_COMMIT, producer_commit=PRODUCER_COMMIT,
        )

    (source / "evidence.txt").write_text("fixture", encoding="utf-8")
    with pytest.raises(ValueError, match="semantic X.Y.Z"):
        bundle.create_bundle(
            source, tmp_path / "bad-version", version="v1.2.3",
            source_commit=SOURCE_COMMIT, producer_commit=PRODUCER_COMMIT,
        )

    occupied = tmp_path / "occupied"
    occupied.mkdir()
    (occupied / "keep.txt").write_text("preserved", encoding="utf-8")
    with pytest.raises(ValueError, match="must be empty"):
        bundle.create_bundle(
            source, occupied, version="1.2.3",
            source_commit=SOURCE_COMMIT, producer_commit=PRODUCER_COMMIT,
        )
    assert (occupied / "keep.txt").read_text(encoding="utf-8") == "preserved"


def test_bundle_rejects_source_outside_the_selected_checkout(tmp_path):
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "evidence.txt").write_text("fixture", encoding="utf-8")
    with pytest.raises(ValueError, match="inside its checkout"):
        bundle.create_bundle(
            outside, tmp_path / "bundle", version="1.2.3",
            source_commit=SOURCE_COMMIT, producer_commit=PRODUCER_COMMIT,
            allowed_root=checkout,
        )


def test_bundle_verifier_rejects_unindexed_files_and_manifest_tampering(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "evidence.txt").write_text("fixture", encoding="utf-8")
    output = tmp_path / "bundle"
    bundle.create_bundle(
        source, output, version="1.2.3", source_commit=SOURCE_COMMIT,
        producer_commit=PRODUCER_COMMIT,
    )
    (output / "extra.txt").write_text("unindexed", encoding="utf-8")
    violations = schema.manual_evidence_bundle_violations(
        output, version="1.2.3", producer_commit=PRODUCER_COMMIT,
    )
    assert any("inventory" in item for item in violations)

    (output / "extra.txt").unlink()
    manifest_path = output / schema.BUNDLE_MANIFEST_NAME
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["release_version"] = "9.9.9"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    violations = schema.manual_evidence_bundle_violations(
        output, version="1.2.3", producer_commit=PRODUCER_COMMIT,
    )
    assert any("version mismatch" in item for item in violations)
