"""Evidence schema and artifact validation for the Qt removal gate."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path, PurePosixPath

try:
    from package_source_identity import PackageSourceIdentityError, source_fingerprint
except ImportError:  # pragma: no cover - imported as scripts.qt_removal_gate_evidence
    from scripts.package_source_identity import PackageSourceIdentityError, source_fingerprint

PACKAGED_CHECKS = (
    "process_started", "wx_runtime_started", "main_frame_created",
    "terminal_readback", "pty_input_output", "pty_resize",
    "remote_file_roundtrip", "job_roundtrip", "files_surface",
    "editor_surface", "jobs_surface", "plugin_ansys_surface",
    "diagnostics_updater_surface", "files_controls", "editor_controls",
    "jobs_controls", "editor_roundtrip", "transfer_queue_render",
    "clean_shutdown", "source_identity", "artifact_integrity",
)
MANUAL_CHECKS = ("launch", "connection", "terminal", "files", "jobs", "plugins", "shutdown")
_FULL_SHA = re.compile(r"[0-9a-fA-F]{40}")
_ARTIFACT_SHA = re.compile(r"[0-9a-fA-F]{64}")


def _common_evidence(
    path: Path, platform: str, schema: str, checks: tuple[str, ...],
    commit: str | None, *, require_commit_match: bool = True,
) -> tuple[str, str | None]:
    if not path.is_file():
        return "MISSING", "file missing"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return "INVALID", "invalid JSON"
    if not isinstance(data, dict) or data.get("schema") != schema:
        return "INVALID", "unsupported or missing schema"
    if not isinstance(data.get("commit"), str) or not _FULL_SHA.fullmatch(data["commit"]):
        return "STALE", "evidence commit provenance is missing or invalid"
    if require_commit_match and data.get("commit") != commit:
        return "STALE", "evidence commit does not match current HEAD"
    if data.get("platform") != platform:
        return "FAIL", "platform does not match evidence path"
    if data.get("result") != "PASS":
        return "FAIL", f"result is {data.get('result', 'missing')}"
    if not isinstance(data.get("artifact"), str) or not data["artifact"].strip():
        return "INVALID", "artifact missing or empty"
    if not isinstance(data.get("artifact_sha256"), str) or not _ARTIFACT_SHA.fullmatch(data["artifact_sha256"]):
        return "INVALID", "artifact SHA-256 missing or invalid"
    values = data.get("checks") if isinstance(data.get("checks"), dict) else {}
    missing = [name for name in checks if values.get(name) != "PASS"]
    if missing:
        return "INVALID", f"mandatory checks not PASS: {', '.join(missing)}"
    return "PASS", None


def read_packaged_evidence(
    path: Path, platform: str, commit: str | None, root: Path | None = None,
) -> tuple[str, str | None]:
    """Validate package provenance, committed inputs, and current artifact bytes."""
    status, reason = _common_evidence(
        path, platform, "wx-packaged-smoke/2", PACKAGED_CHECKS, commit,
        require_commit_match=False,
    )
    if status != "PASS":
        return status, reason
    data = json.loads(path.read_text(encoding="utf-8"))
    repo = (root or Path(__file__).resolve().parents[1]).resolve()
    try:
        current_fingerprint = source_fingerprint(repo)
        provenance_fingerprint = source_fingerprint(repo, data["commit"])
    except PackageSourceIdentityError as exc:
        return "STALE", f"current package source identity unavailable: {exc}"
    if data.get("source_fingerprint") != provenance_fingerprint:
        return "STALE", "package source fingerprint does not match build commit provenance"
    if data.get("source_fingerprint") != current_fingerprint:
        return "STALE", "package source fingerprint does not match current inputs"
    artifact_path = data.get("artifact_path")
    if not isinstance(artifact_path, str) or not artifact_path.strip() or "\\" in artifact_path:
        return "INVALID", "artifact path missing or invalid"
    relative = PurePosixPath(artifact_path)
    if relative.is_absolute() or ".." in relative.parts or "." in relative.parts:
        return "INVALID", "artifact path escapes repository"
    artifact = (repo / Path(*relative.parts)).resolve()
    if repo not in artifact.parents:
        return "INVALID", "artifact path escapes repository"
    if not artifact.is_file():
        return "STALE", "packaged artifact is missing"
    digest = hashlib.sha256()
    try:
        with artifact.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        return "INVALID", f"cannot read packaged artifact: {exc}"
    if digest.hexdigest().lower() != data["artifact_sha256"].lower():
        return "STALE", "packaged artifact bytes do not match evidence SHA-256"
    return "PASS", None


def read_manual_evidence(path: Path, platform: str, commit: str | None) -> tuple[str, str | None]:
    """Manual acceptance remains tied to the exact tested source commit."""
    status, reason = _common_evidence(
        path, platform, "wx-manual-parity/1", MANUAL_CHECKS, commit,
    )
    if status != "PASS":
        return status, reason
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data.get("tester"), str) or not data["tester"].strip():
        return "INVALID", "tester missing or empty"
    if not isinstance(data.get("tested_at"), str) or not data["tested_at"].strip():
        return "INVALID", "tested_at missing or empty"
    try:
        parsed = datetime.fromisoformat(data["tested_at"].replace("Z", "+00:00"))
    except ValueError:
        return "INVALID", "tested_at is not ISO-8601"
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return "INVALID", "tested_at must include a timezone"
    return "PASS", None
