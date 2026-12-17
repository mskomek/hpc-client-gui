"""Strict schema and evidence-integrity checks for final V2 acceptance."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from pathlib import PurePosixPath

SCHEMA_ID = "hpc-client-gui.final-acceptance/1"
MANUAL_SCHEMA_ID = "wx-manual-parity/1"
MANUAL_WAIVER_SCHEMA_ID = "hpc-client-gui.manual-acceptance-waiver/1"
BUNDLE_SCHEMA_ID = "hpc-client-gui.manual-evidence-bundle/1"
BUNDLE_MANIFEST_NAME = "BUNDLE_MANIFEST.json"
PLATFORM_KEYS = ("windows", "linux", "macos_arm64", "macos_x86_64")
MANUAL_PLATFORM_KEYS = ("windows", "linux")
MACOS_MANUAL_WAIVER_KEYS = ("macos_arm64", "macos_x86_64")
USER_MACOS_WAIVER_REASON = (
    "User explicitly instructed: unsigned macOS release; no macOS GUI records."
)
MANUAL_CHECKS = ("launch", "connection", "terminal", "files", "jobs", "plugins", "shutdown")
MANUAL_SCENARIOS = tuple(f"M{number:02d}" for number in range(1, 11))
REQUIRED_PACKAGE_JOBS = (
    "Validate release version",
    "Linux artifacts (Ubuntu 24.04)",
    "Windows artifacts",
    "macOS arm64 artifacts",
    "macOS x86_64 artifacts",
)
REQUIRED_COMPATIBILITY_JOBS = tuple(
    f"AppImage compatibility ({name})" for name in ("ubuntu", "fedora", "opensuse")
)
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
COMMIT_RE = re.compile(r"^[0-9a-fA-F]{40}$")


def canonical_sha256(value: object) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _valid_digest(value: object) -> bool:
    return isinstance(value, str) and SHA256_RE.fullmatch(value) is not None


def _record_without_digest(record: dict, key: str) -> dict:
    return {name: value for name, value in record.items() if name != key}


def seal_acceptance_evidence(data: dict) -> list[str]:
    """Compute missing evidence-index digests and reject supplied mismatches."""
    errors: list[str] = []
    manual = data.get("manual_acceptance")
    if isinstance(manual, dict):
        for platform_name, record in manual.items():
            if not isinstance(record, dict):
                continue
            scenarios = record.get("scenarios")
            if isinstance(scenarios, dict):
                for scenario_id, scenario in scenarios.items():
                    if not isinstance(scenario, dict):
                        continue
                    refs = scenario.get("evidence_refs")
                    if isinstance(refs, list):
                        expected = canonical_sha256(refs)
                        present = scenario.get("evidence_sha256")
                        if present is not None and present != expected:
                            errors.append(f"manual evidence digest mismatch: {platform_name}/{scenario_id}")
                        scenario["evidence_sha256"] = expected
            expected_record = canonical_sha256(_record_without_digest(record, "record_sha256"))
            present_record = record.get("record_sha256")
            if present_record is not None and present_record != expected_record:
                errors.append(f"manual record digest mismatch: {platform_name}")
            record["record_sha256"] = expected_record
    waivers = data.get("manual_acceptance_waivers")
    if isinstance(waivers, dict):
        for platform_name, waiver in waivers.items():
            if not isinstance(waiver, dict):
                continue
            expected = canonical_sha256(_record_without_digest(waiver, "record_sha256"))
            present = waiver.get("record_sha256")
            if present is not None and present != expected:
                errors.append(f"manual waiver digest mismatch: {platform_name}")
            waiver["record_sha256"] = expected
    expected_artifact = canonical_sha256(_record_without_digest(data, "evidence_sha256"))
    present_artifact = data.get("evidence_sha256")
    if present_artifact is not None and present_artifact != expected_artifact:
        errors.append("acceptance evidence digest mismatch")
    data["evidence_sha256"] = expected_artifact
    return errors


def validate_final_acceptance_schema(data: object) -> list[str]:
    """Require Windows/Linux records and explicit unsigned macOS waivers."""
    if not isinstance(data, dict):
        return ["final acceptance must be a JSON object"]
    errors: list[str] = []
    required = (
        "schema", "release_version", "candidate_commit", "candidate_release_run_id",
        "manual_evidence_run_id", "manual_evidence_bundle", "acceptance_workflow_run_id",
        "submitted_by", "package_input_fingerprint",
        "package_set_sha256", "platform_packages", "automated_test_evidence",
        "manual_acceptance", "manual_acceptance_waivers", "evidence_sha256",
    )
    for key in required:
        if key not in data:
            errors.append(f"final acceptance schema missing field: {key}")
    if data.get("schema") != SCHEMA_ID:
        errors.append(f"final acceptance schema must be {SCHEMA_ID}")
    if not _valid_digest(data.get("package_input_fingerprint")):
        errors.append("package_input_fingerprint must be a SHA-256")
    if not _valid_digest(data.get("package_set_sha256")):
        errors.append("package_set_sha256 must be a SHA-256")
    if not COMMIT_RE.fullmatch(str(data.get("candidate_commit", ""))):
        errors.append("candidate_commit must be a full Git SHA")
    if not re.fullmatch(r"[1-9][0-9]*", str(data.get("manual_evidence_run_id", ""))):
        errors.append("manual_evidence_run_id must be a positive integer")
    if not str(data.get("submitted_by", "")).strip():
        errors.append("submitted_by is required")

    bundle = data.get("manual_evidence_bundle")
    if not isinstance(bundle, dict):
        errors.append("manual_evidence_bundle must be an object")
    else:
        if bundle.get("schema") != BUNDLE_SCHEMA_ID:
            errors.append("manual evidence bundle schema is missing or unsupported")
        if str(bundle.get("workflow_run_id", "")) != str(data.get("manual_evidence_run_id", "")):
            errors.append("manual evidence bundle run ID does not match acceptance")
        if not COMMIT_RE.fullmatch(str(bundle.get("producer_commit", ""))):
            errors.append("manual evidence bundle producer commit is invalid")
        if not COMMIT_RE.fullmatch(str(bundle.get("source_commit", ""))):
            errors.append("manual evidence bundle source commit is invalid")
        if not _valid_digest(bundle.get("manifest_sha256")):
            errors.append("manual evidence bundle manifest digest is invalid")

    packages = data.get("platform_packages")
    if not isinstance(packages, dict) or set(packages) != set(PLATFORM_KEYS):
        errors.append("platform_packages must include Windows, Linux, macOS arm64, and macOS x86_64")
        packages = {}
    package_hashes = {}
    for platform_name in PLATFORM_KEYS:
        package = packages.get(platform_name)
        if not isinstance(package, dict):
            errors.append(f"platform package entry is malformed: {platform_name}")
            continue
        if not isinstance(package.get("file"), str) or not package["file"]:
            errors.append(f"platform package filename is missing: {platform_name}")
        digest = package.get("sha256")
        if not _valid_digest(digest):
            errors.append(f"platform package SHA-256 is invalid: {platform_name}")
        else:
            package_hashes[platform_name] = digest.lower()

    automated = data.get("automated_test_evidence")
    if not isinstance(automated, dict):
        errors.append("automated_test_evidence must be an object")
    else:
        if automated.get("schema") != "github-actions-job-inventory/1":
            errors.append("automated test evidence schema is missing or unsupported")
        if str(automated.get("candidate_run_id", "")) != str(data.get("candidate_release_run_id", "")):
            errors.append("automated evidence candidate run ID does not match acceptance")
        if str(automated.get("candidate_commit", "")).lower() != str(data.get("candidate_commit", "")).lower():
            errors.append("automated evidence candidate commit does not match acceptance")
        if automated.get("package_input_fingerprint") != data.get("package_input_fingerprint"):
            errors.append("automated evidence package-input fingerprint does not match acceptance")
        jobs = automated.get("jobs")
        if not isinstance(jobs, list):
            errors.append("automated evidence jobs must be a list")
            jobs = []
        job_names = [job.get("name") for job in jobs if isinstance(job, dict)]
        if len(job_names) != len(set(job_names)):
            errors.append("automated evidence has duplicate job names")
        by_name = {job.get("name"): job.get("conclusion") for job in jobs if isinstance(job, dict)}
        for name in REQUIRED_PACKAGE_JOBS + REQUIRED_COMPATIBILITY_JOBS:
            if by_name.get(name) != "success":
                errors.append(f"automated evidence job is missing or unsuccessful: {name}")
        mode = automated.get("macos_mode")
        verifier = "Verify signed macOS candidate artifacts" if mode == "signed" else "Verify unsigned release inventory"
        if mode not in {"signed", "unsigned"} or by_name.get(verifier) != "success":
            errors.append("automated evidence has no successful verifier for the selected macOS mode")
        if not _valid_digest(automated.get("evidence_sha256")):
            errors.append("automated evidence digest is invalid")
        elif automated.get("evidence_sha256") != canonical_sha256(
            _record_without_digest(automated, "evidence_sha256")
        ):
            errors.append("automated evidence digest mismatch")

    manual = data.get("manual_acceptance")
    if not isinstance(manual, dict) or set(manual) != set(MANUAL_PLATFORM_KEYS):
        errors.append("manual_acceptance must contain exact Windows and Linux package records")
        manual = {}
    for platform_name in MANUAL_PLATFORM_KEYS:
        record = manual.get(platform_name)
        if not isinstance(record, dict):
            errors.append(f"manual acceptance record is missing: {platform_name}")
            continue
        if record.get("schema") != MANUAL_SCHEMA_ID or record.get("result") != "PASS":
            errors.append(f"manual acceptance record is not a PASS for {platform_name}")
        if str(record.get("commit", "")).lower() != str(data.get("candidate_commit", "")).lower():
            errors.append(f"manual acceptance commit mismatch: {platform_name}")
        if record.get("package_input_fingerprint") != data.get("package_input_fingerprint"):
            errors.append(f"manual acceptance package-input fingerprint mismatch: {platform_name}")
        record_package_hash = record.get("package_sha256")
        if (not isinstance(record_package_hash, str)
                or record_package_hash.lower() != package_hashes.get(platform_name)):
            errors.append(f"manual acceptance package SHA-256 mismatch: {platform_name}")
        if not str(record.get("tester_id", "")).strip():
            errors.append(f"manual acceptance tester_id is missing: {platform_name}")
        try:
            tested_at = datetime.fromisoformat(str(record.get("tested_at", "")).replace("Z", "+00:00"))
            if tested_at.tzinfo is None:
                raise ValueError("timezone required")
        except ValueError:
            errors.append(f"manual acceptance tested_at must be ISO-8601 with timezone: {platform_name}")
        checks = record.get("checks")
        if not isinstance(checks, dict) or any(checks.get(key) != "PASS" for key in MANUAL_CHECKS):
            errors.append(f"manual acceptance checks are incomplete or not PASS: {platform_name}")
        scenarios = record.get("scenarios")
        if not isinstance(scenarios, dict) or set(scenarios) != set(MANUAL_SCENARIOS):
            errors.append(f"manual acceptance scenarios must include M01-M10: {platform_name}")
            scenarios = {}
        for scenario_id in MANUAL_SCENARIOS:
            scenario = scenarios.get(scenario_id)
            if not isinstance(scenario, dict) or scenario.get("status") != "PASS":
                errors.append(f"manual scenario is missing or not PASS: {platform_name}/{scenario_id}")
                continue
            refs = scenario.get("evidence_refs")
            if not isinstance(refs, list) or not refs:
                errors.append(f"manual scenario has no evidence references: {platform_name}/{scenario_id}")
                continue
            for ref in refs:
                if not isinstance(ref, dict):
                    errors.append(f"manual evidence reference is malformed: {platform_name}/{scenario_id}")
                    continue
                name, digest = ref.get("path"), ref.get("sha256")
                pure = PurePosixPath(str(name or ""))
                if (not isinstance(name, str) or not name or pure.is_absolute()
                        or ".." in pure.parts or "\\" in name
                        or re.match(r"^[A-Za-z]:", name)):
                    errors.append(f"manual evidence reference path is unsafe: {platform_name}/{scenario_id}")
                if not _valid_digest(digest):
                    errors.append(f"manual evidence reference SHA-256 is invalid: {platform_name}/{scenario_id}")
            if _valid_digest(scenario.get("evidence_sha256")) and scenario["evidence_sha256"] != canonical_sha256(refs):
                errors.append(f"manual scenario evidence digest mismatch: {platform_name}/{scenario_id}")
        if not _valid_digest(record.get("record_sha256")):
            errors.append(f"manual record digest is invalid: {platform_name}")
        elif record["record_sha256"] != canonical_sha256(_record_without_digest(record, "record_sha256")):
            errors.append(f"manual record digest mismatch: {platform_name}")

    waivers = data.get("manual_acceptance_waivers")
    if not isinstance(waivers, dict) or set(waivers) != set(MACOS_MANUAL_WAIVER_KEYS):
        errors.append("manual_acceptance_waivers must contain exact macOS arm64 and x86_64 waivers")
        waivers = {}
    waiver_fields = {
        "schema", "status", "platform", "authorized_by", "authorization_basis",
        "macos_mode", "commit", "package_input_fingerprint", "package_sha256",
        "record_sha256",
    }
    for platform_name in MACOS_MANUAL_WAIVER_KEYS:
        waiver = waivers.get(platform_name)
        if not isinstance(waiver, dict):
            errors.append(f"manual macOS waiver is missing: {platform_name}")
            continue
        if set(waiver) != waiver_fields:
            errors.append(f"manual macOS waiver fields are not exact: {platform_name}")
        if (waiver.get("schema") != MANUAL_WAIVER_SCHEMA_ID
                or waiver.get("status") != "WAIVED"
                or waiver.get("platform") != platform_name):
            errors.append(f"manual macOS waiver identity is invalid: {platform_name}")
        if waiver.get("authorized_by") != "user":
            errors.append(f"manual macOS waiver is not user-authorized: {platform_name}")
        if waiver.get("authorization_basis") != USER_MACOS_WAIVER_REASON:
            errors.append(f"manual macOS waiver reason does not match the user instruction: {platform_name}")
        if (waiver.get("macos_mode") != "unsigned"
                or not isinstance(automated, dict)
                or automated.get("macos_mode") != "unsigned"):
            errors.append(f"manual macOS waiver is only valid for unsigned mode: {platform_name}")
        if str(waiver.get("commit", "")).lower() != str(data.get("candidate_commit", "")).lower():
            errors.append(f"manual macOS waiver commit mismatch: {platform_name}")
        if waiver.get("package_input_fingerprint") != data.get("package_input_fingerprint"):
            errors.append(f"manual macOS waiver package-input fingerprint mismatch: {platform_name}")
        if str(waiver.get("package_sha256", "")).lower() != package_hashes.get(platform_name):
            errors.append(f"manual macOS waiver package SHA-256 mismatch: {platform_name}")
        if not _valid_digest(waiver.get("record_sha256")):
            errors.append(f"manual macOS waiver digest is invalid: {platform_name}")
        elif waiver["record_sha256"] != canonical_sha256(
            _record_without_digest(waiver, "record_sha256")
        ):
            errors.append(f"manual macOS waiver digest mismatch: {platform_name}")

    if not _valid_digest(data.get("evidence_sha256")):
        errors.append("acceptance evidence digest is invalid")
    elif data["evidence_sha256"] != canonical_sha256(_record_without_digest(data, "evidence_sha256")):
        errors.append("acceptance evidence digest mismatch")
    return errors


def manual_evidence_file_violations(data: object, evidence_root: Path) -> list[str]:
    """Hash each referenced manual evidence file inside the supplied bundle."""
    if not isinstance(data, dict):
        return ["manual evidence bundle requires a final acceptance object"]
    try:
        root = evidence_root.resolve(strict=True)
    except OSError as exc:
        return [f"manual evidence bundle is unavailable: {type(exc).__name__}"]
    if not root.is_dir():
        return ["manual evidence bundle path is not a directory"]

    errors: list[str] = []
    manual = data.get("manual_acceptance")
    if not isinstance(manual, dict):
        return ["manual evidence records are missing"]
    for platform_name, record in manual.items():
        if not isinstance(record, dict):
            continue
        scenarios = record.get("scenarios")
        if not isinstance(scenarios, dict):
            continue
        for scenario_id, scenario in scenarios.items():
            if not isinstance(scenario, dict):
                continue
            refs = scenario.get("evidence_refs")
            if not isinstance(refs, list):
                continue
            for ref in refs:
                if not isinstance(ref, dict):
                    continue
                name, expected = ref.get("path"), ref.get("sha256")
                if not isinstance(name, str) or not name or not _valid_digest(expected):
                    continue
                relative = PurePosixPath(name)
                path = root.joinpath(*relative.parts)
                try:
                    resolved = path.resolve(strict=True)
                    resolved.relative_to(root)
                except (OSError, ValueError):
                    errors.append(
                        f"manual evidence file is missing or escapes its bundle: {platform_name}/{scenario_id}"
                    )
                    continue
                if not resolved.is_file():
                    errors.append(f"manual evidence reference is not a file: {platform_name}/{scenario_id}")
                    continue
                digest = hashlib.sha256()
                try:
                    with resolved.open("rb") as stream:
                        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                            digest.update(chunk)
                except OSError as exc:
                    errors.append(
                        f"manual evidence file cannot be read: {platform_name}/{scenario_id} ({type(exc).__name__})"
                    )
                    continue
                if digest.hexdigest() != expected.lower():
                    errors.append(f"manual evidence file SHA-256 mismatch: {platform_name}/{scenario_id}")
    return errors


def manual_evidence_bundle_violations(
    evidence_root: Path, *, version: str, producer_commit: str,
) -> list[str]:
    """Verify the exact inert bundle produced by the manual evidence workflow."""
    try:
        root = evidence_root.resolve(strict=True)
    except OSError as exc:
        return [f"manual evidence bundle is unavailable: {type(exc).__name__}"]
    if not root.is_dir():
        return ["manual evidence bundle path is not a directory"]
    manifest_path = root / BUNDLE_MANIFEST_NAME
    if manifest_path.is_symlink() or not manifest_path.is_file():
        return ["manual evidence bundle manifest is missing or unsafe"]
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return ["manual evidence bundle manifest is unreadable"]
    if not isinstance(manifest, dict):
        return ["manual evidence bundle manifest must be an object"]

    errors: list[str] = []
    if manifest.get("schema") != BUNDLE_SCHEMA_ID:
        errors.append("manual evidence bundle schema is unsupported")
    if manifest.get("release_version") != version:
        errors.append("manual evidence bundle release version mismatch")
    source_commit = manifest.get("source_commit")
    if not isinstance(source_commit, str) or not COMMIT_RE.fullmatch(source_commit):
        errors.append("manual evidence bundle source commit is invalid")
    manifest_producer = manifest.get("producer_commit")
    if (not isinstance(manifest_producer, str)
            or manifest_producer.lower() != producer_commit.lower()):
        errors.append("manual evidence bundle producer commit mismatch")

    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        errors.append("manual evidence bundle file index is empty or malformed")
        files = []
    expected_paths: set[str] = set()
    for item in files:
        if not isinstance(item, dict):
            errors.append("manual evidence bundle file index entry is malformed")
            continue
        name, expected = item.get("path"), item.get("sha256")
        pure = PurePosixPath(str(name or ""))
        if (not isinstance(name, str) or not name or pure.is_absolute()
                or ".." in pure.parts or "\\" in name
                or name == BUNDLE_MANIFEST_NAME):
            errors.append("manual evidence bundle contains an unsafe path")
            continue
        if name in expected_paths:
            errors.append("manual evidence bundle contains a duplicate path")
            continue
        expected_paths.add(name)
        if not _valid_digest(expected):
            errors.append(f"manual evidence bundle SHA-256 is invalid: {name}")
            continue
        path = root.joinpath(*pure.parts)
        try:
            resolved = path.resolve(strict=True)
            resolved.relative_to(root)
        except (OSError, ValueError):
            errors.append(f"manual evidence bundle file is missing or escapes: {name}")
            continue
        if not resolved.is_file():
            errors.append(f"manual evidence bundle entry is not a file: {name}")
            continue
        try:
            digest = hashlib.sha256()
            size = 0
            with resolved.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
                    size += len(chunk)
        except OSError as exc:
            errors.append(f"manual evidence bundle file cannot be read: {name} ({type(exc).__name__})")
            continue
        if digest.hexdigest() != expected.lower():
            errors.append(f"manual evidence bundle SHA-256 mismatch: {name}")
        if item.get("size_bytes") != size:
            errors.append(f"manual evidence bundle size mismatch: {name}")

    actual_paths: set[str] = set()
    try:
        for path in root.rglob("*"):
            if path.is_symlink():
                errors.append("manual evidence bundle contains a symbolic link")
                continue
            if path.is_file() and path != manifest_path:
                actual_paths.add(path.relative_to(root).as_posix())
    except OSError as exc:
        errors.append(f"manual evidence bundle inventory failed: {type(exc).__name__}")
    if actual_paths != expected_paths:
        errors.append("manual evidence bundle file inventory does not match its manifest")

    expected_index = canonical_sha256(files)
    if manifest.get("files_sha256") != expected_index:
        errors.append("manual evidence bundle file-index digest mismatch")
    return errors
