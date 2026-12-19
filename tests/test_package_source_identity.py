from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from scripts.package_source_identity import (
    PackageSourceIdentityError,
    is_package_input,
    source_fingerprint,
)


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def _committed_package(root: Path) -> None:
    _git(root, "init", "--quiet", "--initial-branch=main")
    _git(root, "config", "user.name", "Package Identity Test")
    _git(root, "config", "user.email", "package-identity@example.invalid")
    (root / ".gitignore").write_text(
        "/build/lib/\n/build/bdist.*/\n/build/temp.*/\n/build/hpc-client-cli/\n/build/hpc-client-gui-linux/\n*.egg-info/\n/src/hpc_gui/ignored_source.py\n/.coverage\n/.coverage.*\n/coverage.json\n/coverage.xml\n",
        encoding="utf-8",
    )
    (root / "pyproject.toml").write_text("[build-system]\n", encoding="utf-8")
    (root / "build").mkdir()
    (root / "build" / "wx_packaging.spec").write_text("package spec\n", encoding="utf-8")
    source = root / "src" / "hpc_gui"
    source.mkdir(parents=True)
    (source / "__init__.py").write_text("VERSION = 1\n", encoding="utf-8")
    _git(root, "add", ".")
    _git(root, "commit", "--quiet", "-m", "candidate source")


def test_wheel_build_outputs_do_not_change_source_fingerprint(tmp_path: Path) -> None:
    _committed_package(tmp_path)
    before = source_fingerprint(tmp_path)
    generated = (
        "build/lib/hpc_gui/generated.py",
        "build/bdist.linux-x86_64/wheel/hpc_gui/generated.py",
        "build/temp.linux-x86_64/hpc_gui/generated.c",
        "src/hpc_client_gui.egg-info/SOURCES.txt",
        "hpc_client_gui.egg-info/PKG-INFO",
        ".coverage",
        ".coverage.host.12345",
        "coverage.json",
        "coverage.xml",
        "SBOM.cdx.json",
        "THIRD_PARTY_VERSIONS.txt",
        "QT_LGPL_SOURCES.json",
        "build/hpc-client-gui/Analysis-00.toc",
        "build/hpc-client-gui/BUNDLE-00.toc",
        "build/hpc-client-gui/COLLECT-00.toc",
        "build/hpc-client-cli/Analysis-00.toc",
        "build/hpc-client-cli/COLLECT-00.toc",
        "build/hpc-client-cli/EXE-00.toc",
        "build/hpc-client-cli/PKG-00.pyz",
        "build/hpc-client-cli/PYZ-00.pyz",
        "build/hpc-client-gui-linux/Analysis-00.toc",
        "build/hpc-client-gui-linux/COLLECT-00.toc",
        "build/hpc-client-gui-linux/EXE-00.toc",
        "build/hpc-client-gui-linux/PKG-00.pyz",
        "build/hpc-client-gui-linux/PYZ-00.pyz",
    )
    for relative in generated:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("generated\n", encoding="utf-8")

    assert is_package_input("build/wx_packaging.spec") is True
    assert is_package_input("build/other-package/Analysis-00.toc") is True
    assert is_package_input("build/hpc-client-cli/Analysis-00.toc") is False
    assert is_package_input("build/hpc-client-gui-linux/Analysis-00.toc") is False
    assert all(is_package_input(path) is False for path in generated)
    assert source_fingerprint(tmp_path) == before


def test_untracked_source_still_invalidates_source_fingerprint(tmp_path: Path) -> None:
    _committed_package(tmp_path)
    new_source = tmp_path / "src" / "hpc_gui" / "new_service.py"
    new_source.write_text("def service(): pass\n", encoding="utf-8")

    with pytest.raises(PackageSourceIdentityError, match="uncommitted package inputs"):
        source_fingerprint(tmp_path)


def test_ignored_package_source_still_invalidates_source_fingerprint(tmp_path: Path) -> None:
    _committed_package(tmp_path)
    ignored_source = tmp_path / "src" / "hpc_gui" / "ignored_source.py"
    ignored_source.write_text("def service(): pass\n", encoding="utf-8")

    with pytest.raises(PackageSourceIdentityError, match="uncommitted package inputs"):
        source_fingerprint(tmp_path)


def test_modified_tracked_package_source_still_invalidates_fingerprint(tmp_path: Path) -> None:
    _committed_package(tmp_path)
    source = tmp_path / "src" / "hpc_gui" / "__init__.py"
    source.write_text("VERSION = 2\n", encoding="utf-8")

    with pytest.raises(PackageSourceIdentityError, match="uncommitted package inputs"):
        source_fingerprint(tmp_path)


def test_fetched_pinned_helpers_are_not_source_drift():
    for path in (
        ".cache/vcxsrv/vcxsrv-64.21.1.16.1.installer.exe",
        ".cache/putty/plink-0.85.exe",
        "third_party/vcxsrv/vcxsrv.exe",
        "third_party/vcxsrv/VCXSRV_VERSION.txt",
        "third_party/putty/plink.exe",
    ):
        assert is_package_input(path) is False, path
    # Their pins stay committed package inputs.
    assert is_package_input("scripts/vcxsrv_pin.py") is True
    assert is_package_input("scripts/putty_pin.py") is True
    # Other cache content is still drift.
    assert is_package_input(".cache/other/tool.exe") is True
