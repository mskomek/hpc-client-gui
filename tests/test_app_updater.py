import hashlib
import base64
import os
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from hpc_gui.services import app_updater
from hpc_gui.services.app_updater import (
    UpdateRelease,
    _download,
    build_update_script,
    download_and_verify_release,
    launch_update_installer,
    parse_release_security,
    release_asset_names,
)
from hpc_gui.services.installation_context import InstallationContext
from hpc_gui._wx_updater_state import STATE_CHECKING, STATE_DOWNLOAD_CANCELLED, STATE_DOWNLOADING
from hpc_gui._wx_updater_text import _format_bytes
from hpc_gui.wx_updater_view import WxUpdateDialog


class _Response:
    headers = {"Content-Length": "2"}

    def __init__(self):
        self._chunks = iter((b"a", b"b"))

    def read(self, _size):
        return next(self._chunks, b"")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


@pytest.mark.unit
@pytest.mark.resource
def test_cancelled_update_download_removes_partial_file(monkeypatch, tmp_path: Path):
    monkeypatch.setattr("hpc_gui.services.app_updater._request", lambda *_args, **_kwargs: _Response())
    cancelled = False

    def progress(*_args):
        nonlocal cancelled
        cancelled = True

    with pytest.raises(RuntimeError, match="cancelled"):
        _download("https://example.invalid/update.zip", tmp_path / "update.zip", progress_cb=progress, cancelled=lambda: cancelled)

    assert not (tmp_path / "update.zip.part").exists()


@pytest.mark.unit
@pytest.mark.semantic
def test_download_reports_transferred_and_total_bytes(monkeypatch, tmp_path: Path):
    monkeypatch.setattr("hpc_gui.services.app_updater._request", lambda *_args, **_kwargs: _Response())
    progress = []

    _download("https://example.invalid/update.zip", tmp_path / "update.zip", progress_cb=lambda *args: progress.append(args))

    assert progress[-1] == (100, "", 2, 2)


@pytest.mark.unit
@pytest.mark.semantic
def test_download_percentage_is_actual_package_percentage(monkeypatch, tmp_path: Path):
    monkeypatch.setattr("hpc_gui.services.app_updater._request", lambda *_args, **_kwargs: _Response())
    progress = []

    _download("https://example.invalid/update.zip", tmp_path / "update.zip", progress_cb=lambda *args: progress.append(args))

    assert progress[0] == (50, "", 1, 2)
    assert progress[1] == (100, "", 2, 2)


@pytest.mark.unit
@pytest.mark.semantic
def test_unknown_content_length_reports_bytes_without_fake_percentage(monkeypatch, tmp_path: Path):
    class UnknownLength(_Response):
        headers = {}

    monkeypatch.setattr("hpc_gui.services.app_updater._request", lambda *_args, **_kwargs: UnknownLength())
    progress = []

    _download("https://example.invalid/update.zip", tmp_path / "update.zip", progress_cb=lambda *args: progress.append(args))

    assert progress[0] == (0, "", 1, 0)
    assert progress[-1] == (100, "", 2, 0)


@pytest.mark.release
def test_update_reuses_verified_download(monkeypatch, tmp_path: Path):
    release = UpdateRelease(
        "1.4.2", "v1.4.2", "update.zip", "zip", "update.zip.sha256", "sha", "page",
        signed_artifact={"size": 5, "sha256": hashlib.sha256(b"ready").hexdigest(), "url": "https://github.com/x/update.zip"},
    )
    update_dir = tmp_path / "updates" / "v1.4.2"
    update_dir.mkdir(parents=True)
    archive = update_dir / release.zip_name
    archive.write_bytes(b"ready")
    monkeypatch.setattr("hpc_gui.services.app_updater.app_data_dir", lambda: tmp_path)
    monkeypatch.setattr("hpc_gui.services.app_updater._download", lambda *_args, **_kwargs: pytest.fail("must reuse archive"))

    assert download_and_verify_release(release) == archive


@pytest.mark.unit
@pytest.mark.parametrize("confirm", [False, True])
def test_closing_update_progress_confirms_before_cancel(confirm):
    states = []
    vetoes = []
    timer_stops = []
    dialog = WxUpdateDialog.__new__(WxUpdateDialog)
    dialog.wx = SimpleNamespace(
        YES=1, YES_NO=2, ICON_WARNING=4,
        MessageBox=lambda *_args: int(confirm),
        CallAfter=lambda callback: callback(),
    )
    dialog.dlg = object()
    dialog.state = STATE_DOWNLOADING
    dialog._cancelled = False
    dialog._closed = False
    dialog._pulse_timer = SimpleNamespace(Stop=lambda: timer_stops.append(True))
    dialog._build_for_state = states.append
    dialog._on_close(SimpleNamespace(Veto=lambda: vetoes.append(True)))
    assert dialog._cancelled is confirm
    assert vetoes == [True]
    assert states == ([STATE_DOWNLOAD_CANCELLED] if confirm else [])
    assert timer_stops == ([True] if confirm else [])


@pytest.mark.unit
def test_manual_update_check_shows_splash_before_worker_starts(monkeypatch):
    from hpc_gui import wx_updater_view
    from hpc_gui.wx_shell_settings import run_wx_update_check

    events = []

    def fake_dialog(parent, release):
        assert parent is window
        assert release is None
        return SimpleNamespace(
            _build_for_state=lambda state: events.append(state),
            dlg=SimpleNamespace(Show=lambda: events.append("shown")),
        )

    def fake_thread(*, target, daemon):
        assert callable(target)
        assert daemon is True
        return SimpleNamespace(start=lambda: events.append("worker"))

    window = object()
    monkeypatch.setitem(sys.modules, "wx", SimpleNamespace())
    monkeypatch.setattr(wx_updater_view, "WxUpdateDialog", fake_dialog)
    monkeypatch.setattr(threading, "Thread", fake_thread)
    run_wx_update_check(window)
    assert events == [STATE_CHECKING, "shown", "worker"]


@pytest.mark.unit
def test_update_splash_formats_binary_units():
    assert _format_bytes(1024) == "1.0 KB"
    assert _format_bytes(1024**2) == "1.0 MB"
    assert _format_bytes(1024**3) == "1.0 GB"


@pytest.mark.release
def test_release_assets_are_platform_specific():
    assert release_asset_names("windows_x86_64")[0].endswith(".zip")
    assert release_asset_names("macos_arm64")[0].endswith("_arm64.dmg")
    assert release_asset_names("macos_x86_64")[0].endswith("_x86_64.dmg")
    assert release_asset_names("linux_x86_64", "source", "1.5.6") is None
    assert release_asset_names("linux_x86_64", "linux-appimage", "1.5.6")[0].endswith("x86_64.AppImage")
    assert release_asset_names("linux_x86_64", "linux-deb", "1.5.6") is None
    assert release_asset_names("linux_x86_64", "linux-flatpak", "1.5.6") is None
    assert release_asset_names("linux_x86_64", "linux-retired-package", "1.5.6") is None


@pytest.mark.release
def test_unknown_update_platform_is_rejected():
    with pytest.raises(RuntimeError, match="Unsupported update platform"):
        release_asset_names("macos_ppc64")


@pytest.mark.release
def test_unpackaged_app_never_launches_installer(monkeypatch, tmp_path: Path):
    monkeypatch.setattr("hpc_gui.services.app_updater.current_os", lambda: "macos")

    with pytest.raises(RuntimeError, match="packaged app"):
        launch_update_installer(tmp_path / "update.dmg", "1.5.0")


@pytest.mark.unit
def test_install_handoff_never_shows_complete_before_helper_starts(monkeypatch, tmp_path):
    from hpc_gui import wx_updater_view

    events = []
    splash = SimpleNamespace(
        Show=lambda: events.append("shown at 0%"),
        Destroy=lambda: events.append("destroyed"),
    )
    dialog = WxUpdateDialog.__new__(WxUpdateDialog)
    dialog.release = SimpleNamespace(version="2.0", install_strategy="windows-portable")
    dialog.parent = object()
    dialog._zip_path = tmp_path / "update.zip"
    dialog._artifact_verified = True
    dialog._unsaved_count = lambda: 0
    dialog.dlg = SimpleNamespace(EndModal=lambda _code: events.append("closed"))
    dialog.wx = SimpleNamespace(
        ID_OK=1,
        CallAfter=lambda callback: callback(),
        GetApp=lambda: SimpleNamespace(ExitMainLoop=lambda: events.append("quit")),
    )
    monkeypatch.setattr(wx_updater_view, "show_installing_splash", lambda *_: splash)
    monkeypatch.setattr(
        threading, "Thread",
        lambda *, target, daemon: SimpleNamespace(start=target),
    )

    def launch(path, version, strategy):
        assert (path, version, strategy) == (dialog._zip_path, "2.0", "windows-portable")
        assert events == ["closed", "shown at 0%"]
        events.append("helper started")

    monkeypatch.setattr(app_updater, "launch_update_installer", launch)
    dialog._start_install()
    assert events == ["closed", "shown at 0%", "helper started", "destroyed", "quit"]
    source = Path(wx_updater_view.__file__).read_text(encoding="utf-8")
    assert 'percent = wx.StaticText(panel, label="0%")' in source


@pytest.mark.release
def test_appimage_handoff_runs_helper_from_verified_new_image(monkeypatch, tmp_path: Path):
    current = tmp_path / "current.AppImage"
    package = tmp_path / "new.AppImage"
    current.write_bytes(b"old")
    package.write_bytes(b"new")
    context = InstallationContext(
        "appimage", "APPIMAGE", current, "hpc-client-gui", "1.0", "x86_64",
        "linux-appimage", "identified",
    )
    commands = []

    def popen(command, **_kwargs):
        commands.append(command)
        Path(command[-1]).with_suffix(".ready").write_text("ready", encoding="ascii")
        return SimpleNamespace()

    monkeypatch.setattr(app_updater, "is_frozen_exe", lambda: True)
    monkeypatch.setattr(app_updater, "current_os", lambda: "linux")
    monkeypatch.setattr(app_updater, "detect_installation", lambda: context)
    monkeypatch.setattr(app_updater.subprocess, "Popen", popen)
    app_updater._VERIFIED_UPDATE_ARTIFACTS[package.resolve()] = {
        "size": 3, "sha256": hashlib.sha256(b"new").hexdigest()
    }
    launch_update_installer(package, "2.0", "linux-appimage")
    assert commands[0][:2] == [str(package.resolve()), "--updater-helper"]


@pytest.mark.release
def test_updater_selects_arch_specific_dmg_per_platform():
    # arm64 DMG only for Apple Silicon, x86_64 only for Intel Mac.
    assert release_asset_names("macos_arm64")[0] == "hpc-client-gui_macos_arm64.dmg"
    assert release_asset_names("macos_x86_64")[0] == "hpc-client-gui_macos_x86_64.dmg"
    assert "dmg" not in release_asset_names("windows_x86_64")[0]
    assert release_asset_names("linux_x86_64", "source", "1.5.6") is None


@pytest.mark.contract
def test_security_metadata_parsing_matches_modes():
    signed = {
        "macos_mode": "signed-notarized",
        "developer_id_verification_passed": True,
        "notarization_passed": True,
        "stapling_passed": True,
        "gatekeeper_assessment_passed": True,
    }
    assert parse_release_security(signed) == app_updater.SECURITY_SIGNED
    assert parse_release_security({"macos_mode": "unsigned"}) == app_updater.SECURITY_UNSIGNED
    assert parse_release_security(None) == app_updater.SECURITY_UNKNOWN
    assert parse_release_security({}) == app_updater.SECURITY_UNKNOWN
    # Signing claimed without verification is unknown, never signed.
    unverified = dict(signed, developer_id_verification_passed=False)
    assert parse_release_security(unverified) == app_updater.SECURITY_UNKNOWN


@pytest.mark.contract
def test_missing_security_metadata_defaults_to_unknown():
    release = UpdateRelease("1.5.1", "v1.5.1", "a.zip", "u", "a.sha256", "s", "page")
    assert release.security_status == app_updater.SECURITY_UNKNOWN


@pytest.mark.unit
def test_unknown_installation_is_manual_only():
    context = InstallationContext("unknown", "test", None, "", "", "x86_64", "unsupported", "not identified")
    assert context.capability == "unsupported"


@pytest.mark.unit
def test_windows_update_window_shows_versions_counts_and_translated_text(tmp_path: Path):
    from hpc_gui.services import _app_updater_script as helper

    script = helper.build_update_script(
        zip_path=tmp_path / "update.zip",
        install_dir=tmp_path / "app",
        current_exe=tmp_path / "app" / "hpc-client-gui.exe",
        new_version="2.0.1",
        process_id=7,
        current_version="2.0.0",
        text={
            "title": "HPC Client güncelleniyor",
            "version_change": "Sürüm {current} → {new}",
            "installing": "Dosyalar kuruluyor ({done}/{total})",
            "restart_note": "O'nun notu",
            "unknown_key": "ignored",
        },
    )
    assert "'HPC Client güncelleniyor'" in script
    assert "'Sürüm 2.0.0 → 2.0.1'" in script
    # File counts become a PowerShell -f format; raw file paths are not shown.
    assert "'Dosyalar kuruluyor ({0}/{1})'" in script
    assert '"Extracting: "' not in script and '"Copying: "' not in script
    # Single quotes in translations are escaped for PowerShell literals.
    assert "'O''nun notu'" in script
    assert "ignored" not in script
    # Untranslated keys fall back to English.
    assert "'Extracting files ({0}/{1})'" in script
    assert str(tmp_path / "update.zip").replace("'", "''") in script


@pytest.mark.unit
def test_windows_update_window_without_current_version_shows_target_only(tmp_path: Path):
    from hpc_gui.services import _app_updater_script as helper

    script = helper.build_update_script(
        zip_path=tmp_path / "u.zip",
        install_dir=tmp_path,
        current_exe=tmp_path / "hpc-client-gui.exe",
        new_version="2.0.1",
        process_id=1,
    )
    assert "'Version 2.0.1'" in script
    assert "'Updating HPC Client'" in script


@pytest.mark.unit
def test_windows_update_window_text_keys_exist_in_both_languages():
    import json

    from hpc_gui.services.app_updater import _WINDOWS_HELPER_KEYS

    root = Path(__file__).resolve().parents[1] / "src" / "hpc_gui" / "i18n"
    for lang in ("en", "tr"):
        updates = json.loads((root / f"{lang}.json").read_text(encoding="utf-8"))["updates"]
        missing = [key for key in _WINDOWS_HELPER_KEYS.values() if not updates.get(key)]
        assert not missing, (lang, missing)
        for key in ("helper_extracting_count", "helper_installing_count"):
            assert "{done}" in updates[key] and "{total}" in updates[key]


@pytest.mark.release
@pytest.mark.subprocess
def test_windows_installer_script_has_independent_real_progress_and_rollback(tmp_path: Path):
    script = build_update_script(
        zip_path=tmp_path / "update.zip",
        install_dir=tmp_path / "app",
        current_exe=tmp_path / "app" / "hpc-client-gui.exe",
        new_version="1.5.6",
        process_id=42,
    )

    assert "System.Windows.Forms.Form" in script
    assert "$extractDone += $read" in script
    assert "$copyDone += $read" in script
    assert "[Math]::Max($script:lastProgress" in script
    assert "Rollback started" in script
    assert "New process healthy" in script
    assert "Copy-Item -Path (Join-Path $stagingDir" not in script

    if os.name == "nt":
        encoded = base64.b64encode(script.encode()).decode()
        subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-Command",
                "[scriptblock]::Create([Text.Encoding]::UTF8.GetString("
                f"[Convert]::FromBase64String('{encoded}'))) | Out-Null",
            ],
            check=True,
        )
