"""Build and validate a stable identity for the release package set."""

from __future__ import annotations

import hashlib
import json
import re
import argparse
from collections import Counter
from pathlib import Path

VERSION_RE = re.compile(r"^(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)$")
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
COMMIT_RE = re.compile(r"^[0-9a-fA-F]{40}$")
PACKAGE_FILES = {
    "windows": "hpc-client-gui_windows_onedir.zip",
    "linux": None,
    "macos_arm64": "hpc-client-gui_macos_arm64.dmg",
    "macos_x86_64": "hpc-client-gui_macos_x86_64.dmg",
}


def package_set_identity(manifest: object) -> dict[str, str]:
    """Return a hash for the four publishable platform packages in a manifest."""
    if not isinstance(manifest, dict):
        raise ValueError("release manifest must be a JSON object")
    release = manifest.get("release")
    if not isinstance(release, str) or not release.startswith("v"):
        raise ValueError("release manifest has no versioned release identity")
    version = release[1:]
    if not VERSION_RE.fullmatch(version):
        raise ValueError("release manifest version must use semantic X.Y.Z format")
    commit = manifest.get("main_commit")
    if not isinstance(commit, str) or not COMMIT_RE.fullmatch(commit):
        raise ValueError("release manifest main_commit must be a full Git SHA")
    package_input_fingerprint = manifest.get("package_input_fingerprint")
    if not isinstance(package_input_fingerprint, str) or not SHA256_RE.fullmatch(package_input_fingerprint):
        raise ValueError("release manifest package_input_fingerprint must be a SHA-256")

    required = (
        PACKAGE_FILES["windows"],
        f"hpc-client-gui-{version}-x86_64.AppImage",
        PACKAGE_FILES["macos_arm64"],
        PACKAGE_FILES["macos_x86_64"],
    )
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list):
        raise ValueError("release manifest artifacts must be a list")
    by_name: dict[str, list[object]] = {}
    for entry in artifacts:
        if isinstance(entry, dict) and isinstance(entry.get("file"), str):
            by_name.setdefault(entry["file"], []).append(entry.get("sha256"))
    duplicates = [
        name for name, count in Counter(
            entry["file"] for entry in artifacts
            if isinstance(entry, dict) and isinstance(entry.get("file"), str)
        ).items() if count != 1
    ]
    if duplicates:
        raise ValueError(f"release manifest has duplicate artifact names: {', '.join(sorted(duplicates))}")

    hashes: list[dict[str, str]] = []
    for name in required:
        values = by_name.get(name, [])
        if len(values) != 1:
            raise ValueError(f"release manifest is missing required package: {name}")
        digest = values[0]
        if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
            raise ValueError(f"release manifest has an invalid SHA-256 for {name}")
        hashes.append({"file": name, "sha256": digest.lower()})

    identity = {
        "release": release,
        "main_commit": commit.lower(),
        "package_input_fingerprint": package_input_fingerprint.lower(),
        "artifacts": hashes,
    }
    encoded = json.dumps(identity, sort_keys=True, separators=(",", ":")).encode("utf-8")
    package_hashes = {item["file"]: item["sha256"] for item in hashes}
    return {
        "release_version": version,
        "candidate_commit": commit.lower(),
        "package_input_fingerprint": package_input_fingerprint.lower(),
        "package_set_sha256": hashlib.sha256(encoded).hexdigest(),
        "platform_packages": {
            "windows": {"file": required[0], "sha256": package_hashes[required[0]]},
            "linux": {"file": required[1], "sha256": package_hashes[required[1]]},
            "macos_arm64": {"file": required[2], "sha256": package_hashes[required[2]]},
            "macos_x86_64": {"file": required[3], "sha256": package_hashes[required[3]]},
        },
    }


def package_bytes_violations(package_root: Path, identity: dict[str, object]) -> list[str]:
    """Compare the downloaded candidate package bytes with the release manifest."""
    packages = identity.get("platform_packages")
    if not isinstance(packages, dict):
        return ["release package identity has no platform package inventory"]
    errors: list[str] = []
    for platform_name in ("windows", "linux", "macos_arm64", "macos_x86_64"):
        entry = packages.get(platform_name)
        if not isinstance(entry, dict):
            errors.append(f"release package identity missing platform: {platform_name}")
            continue
        name, expected = entry.get("file"), entry.get("sha256")
        if not isinstance(name, str) or not isinstance(expected, str):
            errors.append(f"release package identity malformed for platform: {platform_name}")
            continue
        matches = [path for path in package_root.rglob(name) if path.is_file()]
        if len(matches) != 1:
            errors.append(f"candidate package bytes missing or duplicated: {name}")
            continue
        hasher = hashlib.sha256()
        with matches[0].open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                hasher.update(chunk)
        digest = hasher.hexdigest()
        if digest != expected:
            errors.append(f"candidate package SHA-256 does not match manifest: {name}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        identity = package_set_identity(json.loads(args.manifest.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(identity, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


def acceptance_identity_violations(
    acceptance: object,
    identity: dict[str, str],
    *,
    expected_version: str,
    expected_commit: str,
    expected_acceptance_run_id: str | None = None,
    expected_candidate_run_id: str | None = None,
) -> list[str]:
    """Require acceptance metadata and hashes to match the exact candidate set."""
    if not isinstance(acceptance, dict):
        return ["acceptance identity requires a JSON object"]
    errors: list[str] = []
    if identity["release_version"] != expected_version:
        errors.append("release manifest version does not match the workflow version")
    if identity["candidate_commit"] != expected_commit.lower():
        errors.append("release manifest commit does not match the workflow source commit")
    input_fingerprint = acceptance.get("package_input_fingerprint")
    if not isinstance(input_fingerprint, str) or input_fingerprint.lower() != identity["package_input_fingerprint"]:
        errors.append("acceptance package-input fingerprint does not match the release manifest")
    if acceptance.get("release_version") != expected_version:
        errors.append("acceptance release_version does not match the workflow version")
    accepted_commit = acceptance.get("candidate_commit")
    if not isinstance(accepted_commit, str) or accepted_commit.lower() != expected_commit.lower():
        errors.append("acceptance candidate_commit does not match the workflow source commit")
    if expected_acceptance_run_id is not None:
        accepted_run_id = acceptance.get("acceptance_workflow_run_id")
        if str(accepted_run_id or "") != str(expected_acceptance_run_id):
            errors.append("acceptance workflow run ID does not match the selected run")
    if expected_candidate_run_id is not None:
        candidate_run_id = acceptance.get("candidate_release_run_id")
        if str(candidate_run_id or "") != str(expected_candidate_run_id):
            errors.append("accepted candidate run ID does not match the selected candidate")
    expected_hash = identity["package_set_sha256"]
    for label, key in (("tested", "tested_sha256"), ("publishing", "publishing_sha256")):
        actual = acceptance.get(key)
        if not isinstance(actual, str) or actual.lower() != expected_hash:
            errors.append(f"acceptance {label} SHA-256 does not match the release package set")
    if acceptance.get("platform_packages") != identity["platform_packages"]:
        errors.append("acceptance platform package hashes do not match the release package manifest")
    return errors


def acceptance_workflow_run_violations(
    run: object,
    jobs_payload: object,
    *,
    expected_run_id: str,
    expected_commit: str,
) -> list[str]:
    """Require the selected run to be a successful exact-source acceptance run."""
    if not isinstance(run, dict):
        return ["acceptance workflow run must be a JSON object"]
    errors: list[str] = []
    if str(run.get("id", "")) != str(expected_run_id):
        errors.append("acceptance workflow run ID does not match the selected run")
    if run.get("name") != "Release Build" or run.get("event") != "workflow_dispatch":
        errors.append("acceptance result must come from a manually dispatched Release Build workflow")
    path = str(run.get("path", "")).split("@", 1)[0]
    if path != ".github/workflows/release.yml":
        errors.append("acceptance result must come from .github/workflows/release.yml")
    if run.get("status") != "completed" or run.get("conclusion") != "success":
        errors.append("acceptance workflow run must complete successfully")
    if str(run.get("head_sha", "")).lower() != expected_commit.lower():
        errors.append("acceptance workflow source commit does not match the release source commit")

    jobs = jobs_payload.get("jobs") if isinstance(jobs_payload, dict) else None
    if not isinstance(jobs, list):
        return errors + ["acceptance workflow run has no jobs inventory"]
    producer_jobs = [
        job for job in jobs
        if isinstance(job, dict) and job.get("name") == "Validate and upload exact-candidate acceptance"
    ]
    if len(producer_jobs) != 1 or producer_jobs[0].get("conclusion") != "success":
        errors.append("acceptance workflow did not successfully validate and upload the exact candidate")
    return errors


def release_input_violations(
    acceptance: object,
    *,
    manifest_path: str,
    expected_version: str,
    expected_commit: str,
    expected_acceptance_run_id: str | None = None,
    expected_candidate_run_id: str | None = None,
) -> list[str]:
    """Load the publishing manifest and compare it with the acceptance result."""
    if not manifest_path:
        return ["release package manifest path is required"]
    try:
        manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
        identity = package_set_identity(manifest)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        return [f"release package manifest is invalid: {exc}"]
    if not expected_version or not expected_commit:
        return ["release version and source commit identity are required"]
    return acceptance_identity_violations(
        acceptance, identity, expected_version=expected_version,
        expected_commit=expected_commit,
        expected_acceptance_run_id=expected_acceptance_run_id,
        expected_candidate_run_id=expected_candidate_run_id,
    )
