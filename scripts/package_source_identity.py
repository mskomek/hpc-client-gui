"""Stable identity for committed inputs that can affect release packages."""

from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path, PurePosixPath


class PackageSourceIdentityError(RuntimeError):
    """Package inputs are dirty or Git cannot establish their identity."""


_EXCLUDED_TREES = (
    "artifacts/",
    "audit/",
    "devtools/",
    "docs/",
    "tests/",
    ".tmp/",
    "dist/",
    "build/audit/",
    "build/wx-artifact/",
    ".venv/",
    "venv/",
    ".pytest_cache/",
)
# Pinned third-party helpers fetched at build time (scripts/fetch_vcxsrv.ps1,
# scripts/fetch_plink.ps1) and their download cache. They are not committed;
# their identity is the SHA-256 pin in the committed scripts/vcxsrv_pin.py and
# scripts/putty_pin.py, which the fetch scripts verify before staging.
_FETCHED_PINNED_TREES = (
    ".cache/vcxsrv/",
    ".cache/putty/",
    "third_party/vcxsrv/",
    "third_party/putty/",
)
# Release generators and PyInstaller write these known outputs beside the
# source tree before packaged smoke runs. They are bundled artifacts, not
# source inputs; keep the exclusion exact so arbitrary build/source drift is
# still rejected.
_GENERATED_RELEASE_OUTPUTS = {
    "SBOM.cdx.json",
    "THIRD_PARTY_VERSIONS.txt",
    "QT_LGPL_SOURCES.json",
}
_GENERATED_PYINSTALLER_TREES = (
    "build/hpc-client-gui/",
    "build/hpc-client-gui-linux/",
    "build/hpc-client-cli/",
)
_DOC_SUFFIXES = {".adoc", ".md", ".rst"}
_CACHE_PARTS = {"__pycache__", ".mypy_cache", ".ruff_cache"}


def is_package_input(path: str) -> bool:
    """Return whether a repository-relative path can affect a release package."""
    normalized = path.replace("\\", "/")
    if normalized.startswith("./"):
        normalized = normalized[2:]
    if normalized in {".coverage", "coverage.json", "coverage.xml"} or normalized.startswith(
        ".coverage."
    ):
        return False
    if normalized in _GENERATED_RELEASE_OUTPUTS or any(
        normalized.startswith(tree) for tree in _GENERATED_PYINSTALLER_TREES
    ):
        return False
    if not normalized or normalized.startswith(_EXCLUDED_TREES + _FETCHED_PINNED_TREES):
        return False
    parts = PurePosixPath(normalized).parts
    if any(part.endswith(".egg-info") for part in parts):
        return False
    if len(parts) >= 2 and parts[0] == "build":
        if parts[1] == "lib" or parts[1].startswith(("bdist.", "temp.")):
            return False
    if any(part in _CACHE_PARTS for part in parts):
        return False
    if PurePosixPath(normalized).suffix.lower() in _DOC_SUFFIXES | {".pyc", ".pyo"}:
        return False
    return True


def _git(root: Path, *args: str) -> bytes:
    try:
        result = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, check=False, timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise PackageSourceIdentityError(f"Git command failed: {exc}") from exc
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise PackageSourceIdentityError(f"Git command failed{': ' + detail if detail else ''}")
    return result.stdout


def source_fingerprint(root: Path, revision: str = "HEAD") -> str:
    """Hash package-input modes, paths, and blob IDs; reject local drift."""
    repo = root.resolve()
    if revision != "HEAD" and not re.fullmatch(r"[0-9a-fA-F]{40}", revision):
        raise PackageSourceIdentityError("source revision must be HEAD or a full commit SHA")
    tree = _git(repo, "ls-tree", "-r", "-z", revision)
    records: list[tuple[str, str, str]] = []
    for record in tree.split(b"\0"):
        if not record:
            continue
        metadata, raw_name = record.split(b"\t", 1)
        mode, _object_type, object_id = metadata.decode("ascii").split(" ", 2)
        name = raw_name.decode("utf-8", errors="strict").replace("\\", "/")
        if is_package_input(name):
            records.append((mode, name, object_id))
    if not records:
        raise PackageSourceIdentityError("no committed package inputs found")

    changed = _git(repo, "diff", "--name-only", "--no-renames", "-z", "HEAD", "--")
    untracked = _git(repo, "ls-files", "--others", "--exclude-standard", "-z")
    ignored = _git(repo, "ls-files", "--others", "--ignored", "--exclude-standard", "-z")
    drift = {
        raw.decode("utf-8", errors="strict").replace("\\", "/")
        for output in (changed, untracked, ignored)
        for raw in output.split(b"\0")
        if raw and is_package_input(raw.decode("utf-8", errors="strict"))
    }
    if drift:
        names = ", ".join(sorted(drift)[:5])
        raise PackageSourceIdentityError(f"uncommitted package inputs: {names}")

    digest = hashlib.sha256()
    for mode, name, object_id in sorted(records, key=lambda item: item[1]):
        digest.update(f"{mode}\0{name}\0{object_id}\n".encode("utf-8"))
    return digest.hexdigest()
