from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hpc_gui.services import putty_manager


def test_fetch_plink_pins_official_binary_and_supports_offline_cache():
    text = (ROOT / "scripts" / "fetch_plink.ps1").read_text(encoding="utf-8")
    assert '"0.85"' in text
    assert "https://the.earth.li/~sgtatham/putty/0.85/w64/plink.exe" in text
    assert "1036448" in text
    assert "969f36879d5716aa1a9811f43a6a6510e8f08372dbeb9695b810b9c776f39c75" in text
    assert "-Offline" in text
    assert "size mismatch" in text and "SHA-256 mismatch" in text


def test_release_entrypoints_fetch_helpers_require_them_and_run_content_gate():
    release = (ROOT / "scripts" / "release.ps1").read_text(encoding="utf-8")
    for token in ("fetch_vcxsrv.ps1", "fetch_plink.ps1", "HPC_REQUIRE_VCXSRV", "HPC_REQUIRE_PLINK"):
        assert token in release
    assert release.index("wx_package_content.py") < release.index("hpc-client-cli.spec")
    build = (ROOT / "scripts" / "build_release.ps1").read_text(encoding="utf-8")
    assert "fetch_plink.ps1" in build
    assert 'if ($Offline) { $plinkArguments += "-Offline" }' in build
    assert "HPC_REQUIRE_PLINK" in build


def test_gui_bundles_plink_and_cli_does_not():
    gui = (ROOT / "build" / "windows" / "hpc-client-gui.spec").read_text(encoding="utf-8")
    assert '"third_party/putty"' in gui
    assert "HPC_REQUIRE_PLINK" in gui
    assert "third_party/putty/plink.exe" in gui
    cli = (ROOT / "build" / "windows" / "hpc-client-cli.spec").read_text(encoding="utf-8").lower()
    assert "putty" not in cli and "plink" not in cli and "vcxsrv" not in cli


def test_shared_plink_lookup_prefers_frozen_bundle_then_path(tmp_path, monkeypatch):
    meipass = tmp_path / "_internal"
    bundled = meipass / "third_party" / "putty" / "plink.exe"
    bundled.parent.mkdir(parents=True)
    bundled.write_bytes(b"plink")
    monkeypatch.setattr(putty_manager.sys, "frozen", True, raising=False)
    monkeypatch.setattr(putty_manager.sys, "_MEIPASS", str(meipass), raising=False)
    monkeypatch.setattr(putty_manager.shutil, "which", lambda _name: "P:/PuTTY/plink.exe")
    assert putty_manager.find_plink_path() == bundled

    bundled.unlink()
    assert putty_manager.find_plink_path() == Path("P:/PuTTY/plink.exe")


def test_shared_plink_lookup_falls_back_to_executable_directory(tmp_path, monkeypatch):
    exe = tmp_path / "app" / "hpc-client-gui.exe"
    exe.parent.mkdir(parents=True)
    bundled = exe.parent / "third_party" / "putty" / "plink.exe"
    bundled.parent.mkdir(parents=True)
    bundled.write_bytes(b"plink")
    monkeypatch.setattr(putty_manager.sys, "frozen", True, raising=False)
    monkeypatch.setattr(putty_manager.sys, "_MEIPASS", str(tmp_path / "missing"), raising=False)
    monkeypatch.setattr(putty_manager.sys, "executable", str(exe))
    monkeypatch.setattr(putty_manager.shutil, "which", lambda _name: "P:/PuTTY/plink.exe")
    assert putty_manager.find_plink_path() == bundled


def test_plink_prompt_only_when_bundled_and_path_are_absent(monkeypatch):
    monkeypatch.setattr(putty_manager.platform, "system", lambda: "Windows")
    monkeypatch.setattr(putty_manager, "find_plink_path", lambda: Path("plink.exe"))
    opened = []
    monkeypatch.setattr(putty_manager.webbrowser, "open", opened.append)
    assert putty_manager.ensure_plink_available(parent=object(), confirm=lambda *_args: True)
    assert opened == []

    monkeypatch.setattr(putty_manager, "find_plink_path", lambda: None)
    assert not putty_manager.ensure_plink_available(parent=object(), confirm=lambda *_args: True)
    assert opened == ["https://www.chiark.greenend.org.uk/~sgtatham/putty/latest.html"]


@pytest.mark.parametrize("language", ["en", "tr"])
def test_windows_x11_strings_describe_bundled_helpers(language):
    import json

    data = json.loads((ROOT / "src" / "hpc_gui" / "i18n" / f"{language}.json").read_text(encoding="utf-8"))
    assert "plink" in data["login"]["x11_autodeps_tip"].lower()
    assert "plink" in data["settings"]["x11_autodeps_tip"].lower()
    assert data["putty"]["needed_msg"]
    assert "source" in data["x11setup"]["windows_missing_intro"].lower() or "kaynak" in data["x11setup"]["windows_missing_intro"].lower()
