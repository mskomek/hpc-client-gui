from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import linux_appimage_distribution_smoke as smoke


@pytest.mark.release
@pytest.mark.semantic
def test_appimage_inventory_requires_checksum_and_rejects_retired_formats(tmp_path: Path) -> None:
    artifact = tmp_path / "hpc-client-gui-1.5.9-x86_64.AppImage"
    artifact.write_bytes(b"test-appimage")
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    artifact.with_name(f"{artifact.name}.sha256").write_text(
        f"{digest}  {artifact.name}\n", encoding="ascii"
    )

    assert smoke.verify_release_inventory(artifact) == digest
    (tmp_path / "hpc-client-gui_1.5.9_amd64.deb").write_bytes(b"retired")
    with pytest.raises(ValueError, match="retired Linux packages"):
        smoke.verify_release_inventory(artifact)


@pytest.mark.release
@pytest.mark.semantic
@pytest.mark.parametrize(
    ("distro", "image"),
    (
        ("ubuntu", "ubuntu:24.04"),
        ("fedora", "fedora:43"),
        ("opensuse", "opensuse/leap:16.0"),
    ),
)
def test_distro_runner_executes_appimage_in_clean_image(distro: str, image: str) -> None:
    command = smoke.container_command(Path("/tmp/app.AppImage"), distro)
    assert command[0] == "docker"
    assert image in command
    assert "APPIMAGE_EXTRACT_AND_RUN=1" in command
    for marker in (
        "check help usage",
        "check version hpc-client-gui",
        "check doctor config_dir",
        "check wx-webkit",
        "check terminal-assets",
        "check no-loaded-qt",
        "ldd \"$binary\"",
    ):
        assert marker in smoke._CONTAINER_SMOKE
    assert command[command.index("--volume") + 1].endswith(":/tmp/hpc-client-gui.AppImage:ro")
    # Only the AppImage-excluded host graphics libraries are provisioned; the
    # bundled GTK/WebKit stack must not be installed from the distribution.
    baseline = command[-1]
    assert baseline == smoke.HOST_GRAPHICS_BASELINE[distro]
    assert "xcb" in baseline and "wayland-client" in baseline
    assert not any(name in baseline for name in ("gtk", "webkit", "python", "wx"))
    assert smoke._CONTAINER_SMOKE.index("host-graphics-baseline") < smoke._CONTAINER_SMOKE.index("check help")
    assert smoke.container_command(Path("/tmp/app.AppImage"), distro, "podman")[0] == "podman"
