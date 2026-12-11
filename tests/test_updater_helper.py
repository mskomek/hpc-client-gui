import os
import plistlib
import stat
import subprocess
from pathlib import Path

import pytest

from hpc_gui.services.updater_helper import (
    APP_ID,
    HelperConfig,
    ProgressGuard,
    install_appimage,
    install_macos,
)


class Process:
    def __init__(self, code=None):
        self.code = code

    def poll(self):
        return self.code


def config(tmp_path: Path, strategy: str, package: Path, target: Path) -> HelperConfig:
    return HelperConfig(strategy, package, target, 1, "2.0.0", "x86_64")


@pytest.mark.unit
def test_progress_guard_never_decreases():
    values = []
    guard = ProgressGuard(lambda value, _status: values.append(value))
    guard(40, "copy")
    guard(20, "copy")
    guard(100, "done")
    assert values == [40, 40, 100]


@pytest.mark.release
@pytest.mark.resource
def test_appimage_copies_bytes_preserves_executable_and_cleans_backup(monkeypatch, tmp_path: Path):
    target = tmp_path / "client.AppImage"
    package = tmp_path / "new.AppImage"
    target.write_bytes(b"old")
    package.write_bytes(b"new" * 1024 * 1024)
    os.chmod(target, 0o755)
    values = []

    monkeypatch.setattr("hpc_gui.services.updater_helper._healthy", lambda _process: True)
    install_appimage(config(tmp_path, "linux-appimage", package, target), lambda value, _status: values.append(value), lambda *_args, **_kwargs: Process())

    assert target.read_bytes() == package.read_bytes()
    if os.name != "nt":
        assert target.stat().st_mode & stat.S_IXUSR
    assert not target.with_name(target.name + ".backup").exists()
    assert values == sorted(values) and values[-1] == 100


@pytest.mark.release
@pytest.mark.resource
def test_appimage_rolls_back_when_new_process_fails(monkeypatch, tmp_path: Path):
    target = tmp_path / "client.AppImage"
    package = tmp_path / "new.AppImage"
    target.write_bytes(b"old")
    package.write_bytes(b"new")
    launches = []

    def popen(command, **_kwargs):
        launches.append(command)
        return Process(1 if len(launches) == 1 else None)

    monkeypatch.setattr("hpc_gui.services.updater_helper._healthy", lambda process: process.code != 1)
    with pytest.raises(RuntimeError, match="exited"):
        install_appimage(config(tmp_path, "linux-appimage", package, target), lambda *_: None, popen)
    assert target.read_bytes() == b"old"
    assert len(launches) == 2


@pytest.mark.release
@pytest.mark.resource
def test_macos_validates_replaces_rolls_back_and_detaches(monkeypatch, tmp_path: Path):
    target = tmp_path / "HPC Client GUI.app"
    source = tmp_path / "mounted" / "HPC Client GUI.app"
    package = tmp_path / "update.dmg"
    package.write_bytes(b"dmg")
    (target / "Contents").mkdir(parents=True)
    (target / "Contents" / "old").write_bytes(b"old")
    executable = source / "Contents" / "MacOS" / "HPC Client GUI"
    executable.parent.mkdir(parents=True)
    executable.write_bytes(b"new")
    (source / "Contents" / "Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier": APP_ID}))
    attach = plistlib.dumps({"system-entities": [{"mount-point": str(source.parent)}]}).decode()
    commands = []

    def runner(command, **_kwargs):
        commands.append(command)
        stdout = attach if command[:2] == ["hdiutil", "attach"] else ("x86_64" if command[0] == "lipo" else "")
        return subprocess.CompletedProcess(command, 0, stdout, "")

    monkeypatch.setattr("hpc_gui.services.updater_helper._healthy", lambda _process: True)
    install_macos(config(tmp_path, "macos-bundle", package, target), lambda *_: None, runner, lambda *_args, **_kwargs: Process())
    assert (target / "Contents" / "MacOS" / "HPC Client GUI").read_bytes() == b"new"
    assert commands[-1][:2] == ["hdiutil", "detach"]
    assert not target.with_name(target.name + ".backup").exists()


@pytest.mark.release
@pytest.mark.resource
def test_macos_rolls_back_after_failed_launch(monkeypatch, tmp_path: Path):
    target = tmp_path / "HPC Client GUI.app"
    source = tmp_path / "mounted" / "HPC Client GUI.app"
    package = tmp_path / "update.dmg"
    package.write_bytes(b"dmg")
    (target / "Contents").mkdir(parents=True)
    (target / "Contents" / "old").write_bytes(b"old")
    executable = source / "Contents" / "MacOS" / "HPC Client GUI"
    executable.parent.mkdir(parents=True)
    executable.write_bytes(b"new")
    (source / "Contents" / "Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier": APP_ID}))
    attach = plistlib.dumps({"system-entities": [{"mount-point": str(source.parent)}]}).decode()

    def runner(command, **_kwargs):
        stdout = attach if command[:2] == ["hdiutil", "attach"] else ("x86_64" if command[0] == "lipo" else "")
        return subprocess.CompletedProcess(command, 0, stdout, "")

    launches = []
    monkeypatch.setattr("hpc_gui.services.updater_helper._healthy", lambda process: process.code != 1)
    with pytest.raises(RuntimeError, match="failed to launch"):
        install_macos(config(tmp_path, "macos-bundle", package, target), lambda *_: None, runner, lambda *_args, **_kwargs: launches.append(True) or Process(1 if len(launches) == 1 else None))
    assert (target / "Contents" / "old").read_bytes() == b"old"
    assert len(launches) == 2
