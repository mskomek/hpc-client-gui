"""Create a hash-indexed, inert bundle from a manual acceptance evidence tree."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path, PurePosixPath

SCHEMA = "hpc-client-gui.manual-evidence-bundle/1"
MANIFEST_NAME = "BUNDLE_MANIFEST.json"
VERSION_RE = re.compile(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)")
COMMIT_RE = re.compile(r"[0-9a-fA-F]{40}")


def create_bundle(
    source_root: Path,
    output_root: Path,
    *,
    version: str,
    source_commit: str,
    producer_commit: str,
    allowed_root: Path | None = None,
) -> dict:
    """Copy only regular files and record their relative paths and SHA-256s."""
    if not VERSION_RE.fullmatch(version):
        raise ValueError("release version must use semantic X.Y.Z format")
    if not COMMIT_RE.fullmatch(source_commit) or not COMMIT_RE.fullmatch(producer_commit):
        raise ValueError("source and producer commits must be full Git SHAs")
    allowed_lexical = (allowed_root or source_root.parent).absolute()
    source_lexical = source_root.absolute()
    if allowed_lexical.is_symlink():
        raise ValueError("manual evidence checkout root may not be a symbolic link")
    try:
        relative_root = source_lexical.relative_to(allowed_lexical)
    except ValueError as exc:
        raise ValueError("manual evidence source must stay inside its checkout") from exc
    current = allowed_lexical
    for part in relative_root.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("manual evidence paths may not contain symbolic links")
    source = source_lexical.resolve(strict=True)
    try:
        source.relative_to(allowed_lexical.resolve(strict=True))
    except ValueError as exc:
        raise ValueError("manual evidence source resolves outside its checkout") from exc
    if not source.is_dir():
        raise ValueError("manual evidence source must be a directory")
    output_lexical = output_root.absolute()
    if output_lexical.is_symlink():
        raise ValueError("manual evidence output directory may not be a symbolic link")
    try:
        output_lexical.relative_to(source)
    except ValueError:
        pass
    else:
        raise ValueError("manual evidence output directory may not be inside its source")
    output_root.mkdir(parents=True, exist_ok=True)
    if any(output_root.iterdir()):
        raise ValueError("manual evidence output directory must be empty")

    files: list[dict] = []
    for path in sorted(source.rglob("*")):
        if path.is_symlink():
            raise ValueError("manual evidence may not contain symbolic links")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError("manual evidence may contain regular files only")
        relative = path.relative_to(source).as_posix()
        pure = PurePosixPath(relative)
        if (not relative or ".." in pure.parts or "\\" in relative
                or relative == MANIFEST_NAME):
            raise ValueError("manual evidence contains an unsafe or reserved path")
        destination = output_root.joinpath(*pure.parts)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination)
        digest = hashlib.sha256()
        size = 0
        with destination.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
                size += len(chunk)
        files.append({"path": relative, "sha256": digest.hexdigest(), "size_bytes": size})

    if not files:
        raise ValueError("manual evidence bundle must contain at least one file")
    manifest = {
        "schema": SCHEMA,
        "release_version": version,
        "source_commit": source_commit.lower(),
        "producer_commit": producer_commit.lower(),
        "files": files,
    }
    canonical = json.dumps(files, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    manifest["files_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    manifest_path = output_root / MANIFEST_NAME
    with manifest_path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(manifest, stream, indent=2, sort_keys=True)
        stream.write("\n")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--allowed-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--producer-commit", required=True)
    args = parser.parse_args()
    try:
        manifest = create_bundle(
            args.source_root, args.output_root, version=args.version,
            source_commit=args.source_commit, producer_commit=args.producer_commit,
            allowed_root=args.allowed_root,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Created {len(manifest['files'])} hash-indexed manual evidence files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
