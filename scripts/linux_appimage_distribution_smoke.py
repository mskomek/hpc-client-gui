"""Run the built Linux AppImage smoke on clean distro container images."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path


DISTRIBUTIONS = {
    "ubuntu": ("Ubuntu 24.04", "ubuntu:24.04"),
    "fedora": ("Fedora 43", "fedora:43"),
    "opensuse": ("openSUSE Leap 16.0", "opensuse/leap:16.0"),
}


# The AppImage bundles GTK3/WebKitGTK but, per the AppImage excludelist, not the
# host graphics stack (X11 XCB, Wayland client, libglvnd GL/EGL, DRM). Every
# desktop provides these; bare server images do not. Install only that baseline
# so the wx/WebKit and ldd checks below exercise the bundle, not the image.
HOST_GRAPHICS_BASELINE = {
    "ubuntu": (
        "apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq"
        " --no-install-recommends libxcb1 libwayland-client0 libwayland-cursor0"
        " libwayland-egl1 libwayland-server0 libgl1 libegl1 libdrm2"
    ),
    "fedora": (
        "dnf -y -q install libxcb libwayland-client libwayland-cursor libwayland-egl"
        " libwayland-server libglvnd-glx libglvnd-egl libdrm"
    ),
    "opensuse": (
        "zypper -n -q install --no-recommends libxcb1 libwayland-client0"
        " libwayland-cursor0 libwayland-egl1 libwayland-server0 libglvnd libdrm2"
    ),
}


_CONTAINER_SMOKE = r"""
set -eu
artifact="$1"
baseline="$2"
sh -eu -c "$baseline" >/tmp/host-graphics-baseline.log 2>&1 || {
    cat /tmp/host-graphics-baseline.log >&2
    printf 'Host graphics baseline installation failed\n' >&2
    exit 1
}
printf 'PASS host-graphics-baseline\n'
check() {
    label="$1"
    expected="$2"
    shift 2
    output=$("$artifact" "$@" 2>&1) || {
        printf '%s\n' "$output" >&2
        printf 'AppImage command failed: %s\n' "$label" >&2
        exit 1
    }
    printf '%s\n' "$output" | grep -Fqi -- "$expected" || {
        printf '%s\n' "$output" >&2
        printf 'AppImage output did not contain the expected marker for %s\n' "$label" >&2
        exit 1
    }
    printf 'PASS %s\n' "$label"
}
check help usage --help
check version hpc-client-gui version
check doctor config_dir doctor environment
check wx-webkit 'wx_webview_backend: webkit' doctor environment
check wx-webview-available 'wx_webview_available: True' doctor environment
check terminal-assets 'terminal_assets_missing: []' doctor environment
check no-loaded-qt 'qt_modules_loaded: []' doctor environment
runtime_dir=$(mktemp -d)
trap 'rm -rf "$runtime_dir"' EXIT
cd "$runtime_dir"
"$artifact" --appimage-extract >/dev/null
binary=squashfs-root/usr/bin/hpc-client-gui
test -x "$binary"
ldd "$binary" > runtime-dependencies.txt
if grep -Fq 'not found' runtime-dependencies.txt; then
    cat runtime-dependencies.txt >&2
    printf 'AppImage has missing shared libraries on this distribution\n' >&2
    exit 1
fi
printf 'PASS runtime-dependencies\n'
"""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_release_inventory(artifact: Path) -> str:
    """Verify a single AppImage and its checksum; reject retired formats."""
    artifact = artifact.resolve()
    if artifact.suffix != ".AppImage" or not artifact.is_file():
        raise ValueError(f"AppImage artifact not found: {artifact}")
    release_dir = artifact.parent
    images = sorted(path for path in release_dir.glob("*.AppImage") if path.is_file())
    if images != [artifact]:
        raise ValueError(f"release directory must contain only the requested AppImage: {images}")
    retired = sorted(
        path.name
        for pattern in ("*.deb", "*.flatpak")
        for path in release_dir.glob(pattern)
        if path.is_file()
    )
    if retired:
        raise ValueError(f"retired Linux packages present in release directory: {retired}")
    checksum_file = artifact.with_name(f"{artifact.name}.sha256")
    if not checksum_file.is_file():
        raise ValueError(f"AppImage checksum sidecar missing: {checksum_file}")
    line = checksum_file.read_text(encoding="ascii").strip()
    match = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?(.+)", line)
    if not match or match.group(2) != artifact.name:
        raise ValueError(f"invalid AppImage checksum sidecar: {checksum_file}")
    actual = sha256(artifact)
    if match.group(1).lower() != actual:
        raise ValueError(f"AppImage checksum mismatch: expected {match.group(1)}, got {actual}")
    return actual


def container_command(artifact: Path, distro: str, runtime: str = "docker") -> list[str]:
    """Build a clean-container command for a supported Linux distribution."""
    try:
        _label, image = DISTRIBUTIONS[distro]
    except KeyError as exc:
        raise ValueError(f"unsupported Linux distribution: {distro}") from exc
    mount = f"{artifact.resolve()}:/tmp/hpc-client-gui.AppImage:ro"
    return [
        runtime, "run", "--rm", "--platform", "linux/amd64",
        "--env", "APPIMAGE_EXTRACT_AND_RUN=1",
        "--volume", mount,
        image, "sh", "-eu", "-c", _CONTAINER_SMOKE,
        "appimage-distro-smoke", "/tmp/hpc-client-gui.AppImage",
        HOST_GRAPHICS_BASELINE[distro],
    ]


def run_smoke(artifact: Path, distro: str) -> int:
    """Run CLI smoke commands in the selected clean distro container."""
    digest = verify_release_inventory(artifact)
    artifact = artifact.resolve()
    artifact.chmod(artifact.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    label, image = DISTRIBUTIONS[distro]
    runtime = os.environ.get("CONTAINER_RUNTIME", "docker")
    if runtime not in {"docker", "podman"} or shutil.which(runtime) is None:
        raise ValueError(f"container runtime is unavailable or unsupported: {runtime}")
    command = container_command(artifact, distro, runtime)
    print(f"AppImage SHA-256: {digest}")
    print(f"Distribution: {label} ({image})")
    print("+", " ".join(command))
    result = subprocess.run(command, text=True, capture_output=True, timeout=1800)
    if result.stdout:
        print(result.stdout, end="")
    if result.returncode:
        if result.stderr:
            print(result.stderr, file=sys.stderr, end="")
        print(f"AppImage compatibility smoke failed on {label} (exit {result.returncode}).", file=sys.stderr)
        return result.returncode or 1
    print(f"AppImage compatibility smoke passed on {label}.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--distro", choices=tuple(DISTRIBUTIONS), required=True)
    args = parser.parse_args(argv)
    try:
        return run_smoke(args.artifact, args.distro)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        print(f"linux_appimage_distribution_smoke: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
