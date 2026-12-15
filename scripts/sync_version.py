#!/usr/bin/env python3
"""Synchronize generated/runtime version declarations from one version input."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")


def sync_version(root: Path, version: str) -> None:
    if not SEMVER.fullmatch(version):
        raise ValueError("version must be semantic X.Y.Z")
    project_text = (root / "pyproject.toml").read_text(encoding="utf-8")
    current_match = re.search(r'(?m)^version = "([^"]+)"$', project_text)
    if not current_match:
        raise ValueError("version declaration not found: pyproject.toml")
    current_version_pattern = re.escape(current_match.group(1))
    files = {
        "pyproject.toml": [(r'(?m)^version = "[^"]+"\r?$', f'version = "{version}"')],
        "src/hpc_gui/__init__.py": [(r"__version__ = '[^']+'", f"__version__ = '{version}'")],
        "src/hpc_gui/cli/_contracts.py": [(r'CLI_VERSION = "[^"]+"', f'CLI_VERSION = "{version}"')],
        "build/windows/version_info.txt": [
            (r"filevers=\(\d+, \d+, \d+, \d+\)", f"filevers=({', '.join(version.split('.'))}, 0)"),
            (r"prodvers=\(\d+, \d+, \d+, \d+\)", f"prodvers=({', '.join(version.split('.'))}, 0)"),
            (r"(FileVersion|ProductVersion)', '\d+\.\d+\.\d+'", lambda m: f"{m.group(1)}', '{version}'"),
        ],
        "build/macos/hpc-client-gui.spec": [
            (r'(APP_VERSION", ")[^"]+(")', rf'\g<1>{version}\g<2>'),
        ],
        "docs/wiki/Release-History.md": [(r"current version is \*\*[^*]+\*\*", f"current version is **{version}**")],
        "docs/wiki/Release-History-TR.md": [(r"Geçerli sürüm \*\*[^*]+\*\*", f"Geçerli sürüm **{version}**")],
        "docs/wiki/Compatibility-and-Support-Matrix.md": [
            (r"(?m)^Current version: \*\*[^*]+\*\*\r?$", f"Current version: **{version}**"),
        ],
        "docs/wiki/Compatibility-and-Support-Matrix-TR.md": [
            (r"(?m)^Geçerli sürüm: \*\*[^*]+\*\*\r?$", f"Geçerli sürüm: **{version}**"),
        ],
        "docs/wiki/Installation-Windows.md": [
            (rf"version {current_version_pattern}", f"version {version}"),
        ],
        "docs/wiki/Installation-Windows-TR.md": [
            (rf"{current_version_pattern} sürümü için", f"{version} sürümü için"),
        ],
        "docs/wiki/Installation-Linux.md": [(current_version_pattern, version)],
        "docs/wiki/Installation-Linux-TR.md": [(current_version_pattern, version)],
    }
    for relative, replacements in files.items():
        path = root / relative
        with path.open("r", encoding="utf-8", newline="") as stream:
            text = stream.read()
        for pattern, replacement in replacements:
            text, count = re.subn(pattern, replacement, text)
            if not count:
                raise ValueError(f"version declaration not found: {relative}")
        with path.open("w", encoding="utf-8", newline="") as stream:
            stream.write(text)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args()
    sync_version(args.root.resolve(), args.version)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
