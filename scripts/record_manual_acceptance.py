"""Record a human's packaged wx acceptance session for Windows or Linux."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Callable

from final_acceptance_schema import MANUAL_CHECKS, MANUAL_SCHEMA_ID, MANUAL_SCENARIOS, canonical_sha256

SCENARIO_TITLES = (
    "Launch the packaged application",
    "Connect to an authorized SSH host",
    "Use terminal input and keyboard shortcuts",
    "Browse files and transfer a harmless file",
    "Exercise directory and transfer safeguards",
    "Inspect a scheduler job and output",
    "Open an installed allowlisted plugin tool",
    "Edit and save a file",
    "Shut down during background activity",
    "Verify settings and a short repeat session",
)
CONFIRMATION_PHRASE = "I personally performed these tests"
VERSION_RE = re.compile(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)$")
COMMIT_RE = re.compile(r"[0-9a-fA-F]{40}$")
SHA256_RE = re.compile(r"[0-9a-fA-F]{64}$")


class ConfirmationError(ValueError):
    """The human did not confirm the record."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_evidence_file(evidence_root: Path, raw: str) -> tuple[str, Path]:
    if "\\" in raw or not raw.strip():
        raise ValueError("evidence paths must be non-empty relative POSIX paths")
    relative = PurePosixPath(raw)
    if (relative.is_absolute() or ".." in relative.parts or "." in relative.parts
            or re.match(r"^[A-Za-z]:", raw)):
        raise ValueError(f"unsafe evidence path: {raw}")
    root = evidence_root.resolve(strict=True)
    if not root.is_dir() or evidence_root.is_symlink():
        raise ValueError("evidence-dir must be a real directory")
    source = root.joinpath(*relative.parts)
    current = root
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError(f"evidence path may not contain symlinks: {raw}")
    resolved = source.resolve(strict=True)
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"evidence path escapes evidence-dir: {raw}") from exc
    if not resolved.is_file():
        raise ValueError(f"evidence path is not a regular file: {raw}")
    return relative.as_posix(), resolved


def record_manual_acceptance(
    *, version: str, platform: str, package: Path, commit: str,
    package_input_fingerprint: str, tester_id: str, evidence_dir: Path,
    output_root: Path, input_fn: Callable[[str], str] = input,
    print_fn: Callable[[str], None] = print,
    now: datetime | None = None,
) -> dict:
    """Collect interactive results; write nothing until the exact phrase is typed."""
    if not VERSION_RE.fullmatch(version):
        raise ValueError("version must use semantic X.Y.Z format")
    if platform not in {"windows", "linux"}:
        raise ValueError("platform must be windows or linux")
    if not COMMIT_RE.fullmatch(commit):
        raise ValueError("commit must be a full Git SHA")
    if not SHA256_RE.fullmatch(package_input_fingerprint):
        raise ValueError("package-input fingerprint must be a SHA-256")
    if not tester_id.strip():
        raise ValueError("tester-id must be non-empty")
    package = package.resolve(strict=True)
    if not package.is_file():
        raise ValueError("package must be a regular file")
    package_sha256 = _sha256(package)

    scenarios: dict[str, dict] = {}
    copied: dict[str, tuple[Path, str]] = {}
    for scenario_id, title in zip(MANUAL_SCENARIOS, SCENARIO_TITLES):
        print_fn(f"\n{scenario_id}: {title}")
        status = input_fn("Result (PASS/FAIL): ").strip().upper()
        if status not in {"PASS", "FAIL"}:
            raise ValueError("scenario result must be PASS or FAIL")
        raw_paths = input_fn("Evidence files under evidence-dir (comma-separated): ")
        refs = []
        for raw_path in (item.strip() for item in raw_paths.split(",")):
            if not raw_path:
                continue
            relative, source = _safe_evidence_file(evidence_dir, raw_path)
            target_relative = f"{platform}/{relative}"
            digest = _sha256(source)
            previous = copied.get(target_relative)
            if previous and previous[1] != digest:
                raise ValueError(f"evidence output path collision: {target_relative}")
            copied[target_relative] = (source, digest)
            refs.append({"path": target_relative, "sha256": digest})
        if not refs:
            raise ValueError(f"{scenario_id} requires at least one evidence file")
        scenarios[scenario_id] = {
            "status": status,
            "evidence_refs": refs,
            "evidence_sha256": canonical_sha256(refs),
        }

    checks = {}
    for check in MANUAL_CHECKS:
        answer = input_fn(f"Check {check} (PASS/FAIL): ").strip().upper()
        if answer not in {"PASS", "FAIL"}:
            raise ValueError(f"check {check} must be PASS or FAIL")
        checks[check] = answer

    print_fn(f"Type exactly: {CONFIRMATION_PHRASE}")
    if input_fn("Confirmation: ") != CONFIRMATION_PHRASE:
        raise ConfirmationError("confirmation phrase did not match; no record was written")

    timestamp = now or datetime.now(timezone.utc)
    if timestamp.tzinfo is None:
        raise ValueError("record timestamp must include a timezone")
    record = {
        "schema": MANUAL_SCHEMA_ID,
        "result": "PASS" if all(s["status"] == "PASS" for s in scenarios.values())
        and all(value == "PASS" for value in checks.values()) else "FAIL",
        "commit": commit.lower(),
        "package_input_fingerprint": package_input_fingerprint.lower(),
        "package_sha256": package_sha256,
        "tester_id": tester_id.strip(),
        "tested_at": timestamp.isoformat(),
        "checks": checks,
        "scenarios": scenarios,
    }
    record["record_sha256"] = canonical_sha256(record)

    output_root.mkdir(parents=True, exist_ok=True)
    if output_root.is_symlink() or not output_root.is_dir():
        raise ValueError("output-root must be a real directory")
    platform_root = output_root / platform
    platform_root.mkdir(parents=True, exist_ok=True)
    if platform_root.is_symlink() or not platform_root.is_dir():
        raise ValueError("platform evidence directory must be a real directory")
    resolved_output = output_root.resolve(strict=True)
    for relative, (source, _digest) in copied.items():
        destination = output_root.joinpath(*PurePosixPath(relative).parts)
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            destination.parent.resolve(strict=True).relative_to(resolved_output)
        except ValueError as exc:
            raise ValueError(f"output evidence path escapes output-root: {relative}") from exc
        if destination.exists():
            if _sha256(destination) != _sha256(source):
                raise FileExistsError(f"refusing to overwrite evidence: {relative}")
        else:
            shutil.copyfile(source, destination)
    record_path = output_root / f"{platform}.json"
    with record_path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(record, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print_fn(f"Wrote {record_path}")
    return record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--platform", choices=("windows", "linux"), required=True)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--package-input-fingerprint", required=True)
    parser.add_argument("--tester-id", required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--output-root", type=Path)
    args = parser.parse_args(argv)
    output_root = args.output_root or Path("release-acceptance") / f"v{args.version}" / "manual-evidence"
    try:
        record_manual_acceptance(
            version=args.version, platform=args.platform, package=args.package,
            commit=args.commit, package_input_fingerprint=args.package_input_fingerprint,
            tester_id=args.tester_id, evidence_dir=args.evidence_dir,
            output_root=output_root,
        )
    except (OSError, ValueError) as exc:
        print(f"manual acceptance recording failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
