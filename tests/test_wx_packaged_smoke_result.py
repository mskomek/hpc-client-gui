"""The packaged smoke verdict includes checks finalized after child runtime."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest


pytestmark = [pytest.mark.packaging, pytest.mark.regression]


def test_all_candidate_checks_pass_only_after_identity_checks_finalize(tmp_path, monkeypatch):
    root = Path(__file__).parents[1]
    scripts = str(root / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import wx_packaged_smoke as runner

    artifact_dir = tmp_path / "dist"
    artifact_dir.mkdir()
    artifact = artifact_dir / "candidate.exe"
    artifact.write_bytes(b"candidate")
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
