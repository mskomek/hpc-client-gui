"""The packaged smoke verdict includes checks finalized after child runtime."""

from __future__ import annotations

import json
import struct
import sys
import tomllib
from pathlib import Path

import pytest


pytestmark = [pytest.mark.packaging, pytest.mark.regression]
PROJECT_VERSION = tomllib.loads(
    (Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8")
)["project"]["version"]


@pytest.mark.parametrize(
    ("platform_name", "artifact_path", "expected"),
    [
        ("windows", "dist/hpc-client-gui/hpc-client-gui.exe", True),
        ("linux", "dist/hpc-client-gui/hpc-client-gui", True),
        (
            "linux",
            f"dist/releases/v{PROJECT_VERSION}/hpc-client-gui-{PROJECT_VERSION}-x86_64.AppImage",
            True,
        ),
        (
            "macos",
            "dist/HPC Client GUI.app/Contents/MacOS/HPC Client GUI",
            True,
        ),
        ("windows", "dist/hpc-client-gui/stub.py", False),
        ("linux", f"dist/releases/v{PROJECT_VERSION}/stub.py", False),
        ("macos", "dist/stub.py", False),
        ("windows", "dist/random.exe", False),
    ],
)
def test_candidate_artifact_path_matches_release_output(platform_name, artifact_path, expected):
    root = Path(__file__).parents[1]
    scripts = str(root / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from wx_packaged_smoke_contract import is_candidate_package_path

    assert is_candidate_package_path(artifact_path, platform_name) is expected


@pytest.mark.parametrize(
    ("platform_name", "valid_header"),
    [
        ("windows", b"MZ" + b"\0" * 58 + struct.pack("<I", 0x40) + b"PE\0\0\x64\x86"),
        (
            "linux",
            b"\x7fELF\x02\x01\x01" + b"\0" * 9 + struct.pack("<HH", 3, 0x3E)
            + b"\0" * 44,
        ),
        (
            "macos",
            b"\xcf\xfa\xed\xfe" + struct.pack("<I", 0x01000007)
            + b"\0" * 4 + struct.pack("<I", 2) + b"\0" * 16,
        ),
    ],
)
def test_executable_format_check_accepts_release_binary_headers(
    tmp_path, platform_name, valid_header
):
    root = Path(__file__).parents[1]
    scripts = str(root / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from wx_packaged_smoke_contract import has_candidate_executable_format

    artifact = tmp_path / "candidate"
    artifact.write_bytes(valid_header)

    assert has_candidate_executable_format(artifact, platform_name) is True


@pytest.mark.parametrize("platform_name", ["windows", "linux", "macos"])
def test_executable_format_check_rejects_python_stub(tmp_path, platform_name):
    root = Path(__file__).parents[1]
    scripts = str(root / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from wx_packaged_smoke_contract import has_candidate_executable_format

    artifact = tmp_path / "candidate"
    artifact.write_text("#!/usr/bin/env python3\nprint('fake package')\n", encoding="utf-8")

    assert has_candidate_executable_format(artifact, platform_name) is False


def test_all_candidate_checks_pass_only_after_identity_checks_finalize(tmp_path, monkeypatch):
    root = Path(__file__).parents[1]
    scripts = str(root / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import wx_packaged_smoke as runner

    artifact_dir = tmp_path / "dist" / "hpc-client-gui"
    artifact_dir.mkdir(parents=True)
    artifact = artifact_dir / "hpc-client-gui.exe"
    artifact.write_bytes(
        b"MZ" + b"\0" * 58 + struct.pack("<I", 0x40) + b"PE\0\0\x64\x86"
    )
    output = tmp_path / "smoke.json"
    temp_root = tmp_path / ".tmp"
    temp_root.mkdir()
    monkeypatch.setattr(runner, "ROOT", tmp_path)
    monkeypatch.setattr(runner, "TEMP_ROOT", temp_root)
    monkeypatch.setattr(runner, "source_fingerprint", lambda _root: "a" * 64)
    monkeypatch.setattr(runner, "current_commit", lambda: "edca1d50")
    monkeypatch.setattr(runner, "_plugin_commit", lambda: "fixture")
    monkeypatch.setattr(runner, "format_artifact_identity", lambda **_kwargs: "fixture")

    class FixtureRoot:
        name = str(tmp_path / "ssh")

        def cleanup(self):
            pass

    class FixtureServer:
        port = 2222
        pty_sizes = [(96, 31, 0, 0)]
        resize_sizes = [(123, 45, 0, 0)]

        def __exit__(self, *_args):
            pass

    monkeypatch.setattr(
        runner,
        "_start_loopback_ssh",
        lambda _output: (FixtureRoot(), FixtureServer(), "user", "unused"),
    )
    monkeypatch.setattr(runner, "_artifact_command", lambda *_args: ["fixture"])
    created_dirs = []

    def clean_room(prefix):
        directory = temp_root / f"{prefix}{len(created_dirs)}"
        directory.mkdir()
        created_dirs.append(directory)
        return directory

    monkeypatch.setattr(runner, "_clean_room_dir", clean_room)

    def child(_cmd, *, env, **_kwargs):
        runtime = {
            "schema": "wx-packaged-runtime/1",
            "result": "PASS",
            "checks": {name: "PASS" for name in runner.REQUIRED_CHECKS},
            "observation": {},
        }
        Path(env["HPC_GUI_PACKAGED_SMOKE_OUTPUT"]).write_text(
            json.dumps(runtime), encoding="utf-8"
        )
        return 0, "", "", False

    monkeypatch.setattr(runner, "_run_child", child)
    monkeypatch.setattr(
        runner,
        "finalize_runtime_observation",
        lambda runtime, **_kwargs: runtime,
    )

    evidence = runner.run_packaged_smoke(artifact, "windows", output, timeout=5)

    assert all(value == "PASS" for value in evidence["checks"].values())
    assert evidence["result"] == "PASS"
    assert json.loads(output.read_text(encoding="utf-8"))["result"] == "PASS"
