"""Release and local-builder contracts for the Linux AppImage-only package."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RELEASE_WORKFLOW = ROOT / ".github/workflows/release.yml"
LOCAL_RELEASE = ROOT / "scripts/build_release.ps1"


def test_local_release_normalizes_linux_command_and_propagates_failures() -> None:
    local_release = LOCAL_RELEASE.read_text(encoding="utf-8")
    assert "$linuxCommand = $linuxCommand -replace '\\r?\\n'," in local_release
    assert "$linuxExitCode = $LASTEXITCODE" in local_release
    assert "$linuxScriptDirectory = Join-Path $Root" in local_release
    assert "[System.IO.File]::WriteAllText($linuxScriptPath, $linuxCommand, $utf8NoBom)" in local_release
    assert '"bash", "/work/.tmp/$linuxScriptName"' in local_release
    assert "finally {" in local_release
    assert '$ErrorActionPreference = "Continue"' in local_release
    assert "& docker @linuxDockerArguments 2>&1" in local_release
    assert "pyinstaller -y --clean build/windows/hpc-client-gui.spec 2>&1" in local_release
    assert "pyinstaller -y --clean build/windows/hpc-client-cli.spec 2>&1" in local_release
    assert 'if ($linuxExitCode -ne 0)' in local_release
    assert "flatpak" not in local_release.casefold()


def test_release_workflow_keeps_linux_smoke_without_package_managers() -> None:
    workflow = RELEASE_WORKFLOW.read_text(encoding="utf-8").casefold()
    assert "linux_release_smoke.py --binary" in workflow
    assert "wx_packaged_smoke.py" in workflow
    assert "flatpak" not in workflow
    assert "*.deb" not in workflow


def test_release_workflow_smokes_the_built_appimage_gui() -> None:
    workflow = RELEASE_WORKFLOW.read_text(encoding="utf-8")
    assert 'APPIMAGE_EXTRACT_AND_RUN: "1"' in workflow
    assert 'HPC_GUI_TEST_XVFB_ISOLATED: "1"' in workflow
    assert (
        "--artifact dist/releases/v${{ needs.validate-release-version.outputs.version }}/"
        "hpc-client-gui-${{ needs.validate-release-version.outputs.version }}-x86_64.AppImage"
    ) in workflow
    assert (
        "--output dist/releases/v${{ needs.validate-release-version.outputs.version }}/"
        "linux-appimage-wx-packaged-smoke.json"
    ) in workflow


def test_linux_distro_compatibility_checks_remain_in_scope() -> None:
    matrix = (ROOT / "docs/wiki/Compatibility-and-Support-Matrix.md").read_text(encoding="utf-8")
    test_files = (
        ROOT / "tests/test_linux_release.py",
        ROOT / "tests/test_linux_release_smoke.py",
        ROOT / "tests/test_linux_x11.py",
        ROOT / "tests/test_wx_linux_audit.py",
    )
    assert "Ubuntu LTS, Fedora, and openSUSE" in matrix
    assert "Linux distribution compatibility checks" in " ".join(matrix.split())
    assert all(path.is_file() for path in test_files)
    workflow = RELEASE_WORKFLOW.read_text(encoding="utf-8")
    smoke = (ROOT / "scripts/linux_appimage_distribution_smoke.py").read_text(encoding="utf-8")
    for distro in ("ubuntu", "fedora", "opensuse"):
        assert distro in workflow
        assert f'"{distro}"' in smoke
    assert "appimage-distribution-compatibility" in workflow
    assert "APPIMAGE_EXTRACT_AND_RUN=1" in smoke
    assert "*.deb" in smoke and "*.flatpak" in smoke
