"""X11 setup guide dialog: renders, refreshes, links and state text (wx, xvfb)."""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

wx = pytest.importorskip("wx")
pytestmark = [pytest.mark.gui, pytest.mark.wx]

from hpc_gui.core.i18n import current_language, set_language, t
from hpc_gui.services import embedded_xserver as embedded
from hpc_gui.services.x11_setup_links import VCXSRV_RELEASES_URL, XQUARTZ_URL
from hpc_gui.wx_x11_setup_dialog import WxX11SetupDialog
import hpc_gui.wx_x11_setup_dialog as dialog_module


@pytest.fixture(autouse=True)
def _restore_language():
    try:
        previous = current_language()
    except Exception:
        previous = None
    yield
    if previous in ("en", "tr"):
        try:
            set_language(previous)
        except Exception:
            pass


def _all_labels(dialog) -> list[str]:
    texts: list[str] = []

    def visit(window) -> None:
        for child in window.GetChildren():
            try:
                get_label = getattr(child, "GetLabel", None)
                if callable(get_label):
                    texts.append(str(get_label()))
            except Exception:
                pass
            try:
                visit(child)
            except Exception:
                pass

    visit(dialog.dlg)
    return texts


def _make_dialog(frame, platform: str) -> WxX11SetupDialog:
    return WxX11SetupDialog(frame, platform=platform)


def _pump_until(predicate, timeout: float = 10.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            wx.YieldIfNeeded()
        except Exception:
            pass
        try:
            if predicate():
                return True
        except Exception:
            pass
        time.sleep(0.05)
    try:
        return bool(predicate())
    except Exception:
        return False


def _bundled_status():
    return embedded.EmbeddedXStatus(
        available=True, source="bundled", running=True, display="127.0.0.1:10", last_error=""
    )


def _missing_status():
    return embedded.EmbeddedXStatus(
        available=False, source=None, running=False, display=None, last_error="nope"
    )


def test_renders_in_en_and_tr_without_missing_keys():
    previous = current_language()
    _app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    try:
        for lang in ("en", "tr"):
            set_language(lang)
            for platform in ("windows", "linux", "macos"):
                dialog = _make_dialog(frame, platform)
                try:
                    wx.YieldIfNeeded()
                    labels = _all_labels(dialog)
                    assert labels, "dialog must have visible labels"
                    joined = "\n".join(labels)
                    assert "[missing" not in joined
                    assert "[x11" not in joined
                    assert "[x11setup" not in joined
                    assert t("x11setup.title") == dialog.dlg.GetTitle()
                finally:
                    dialog.Destroy()
    finally:
        frame.Destroy()
        set_language(previous)


def test_check_again_refreshes_bundled_vs_missing(monkeypatch):
    set_language("en")
    _app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    states = {"current": _bundled_status()}

    def fake_server():
        return SimpleNamespace(status=lambda: states["current"], stop=lambda: None)

    monkeypatch.setattr(embedded, "get_embedded_xserver", fake_server)
    dialog = _make_dialog(frame, "windows")
    try:
        assert _pump_until(
            lambda: t("x11setup.windows_built_in").replace("✓ ", "") in dialog.local_body.GetLabel()
        ), dialog.local_body.GetLabel()

        states["current"] = _missing_status()
        dialog.refresh()
        wx.YieldIfNeeded()
        assert _pump_until(lambda: t("x11setup.windows_step1") in dialog.local_body.GetLabel()), (
            dialog.local_body.GetLabel()
        )
    finally:
        dialog.Destroy()
        frame.Destroy()


def test_status_read_happens_off_gui_thread(monkeypatch):
    """The dialog's status read must never run on the GUI thread."""
    set_language("en")
    gui_thread = threading.current_thread()
    seen: dict = {}

    def fake_status():
        seen["thread"] = threading.current_thread()
        return _bundled_status()

    def fake_server():
        return SimpleNamespace(status=fake_status, stop=lambda: None)

    monkeypatch.setattr(embedded, "get_embedded_xserver", fake_server)
    _app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    dialog = _make_dialog(frame, "windows")
    try:
        assert _pump_until(
            lambda: t("x11setup.windows_built_in").replace("✓ ", "") in dialog.local_body.GetLabel()
        )
        assert seen.get("thread") is not None, "status() was never called"
        assert seen["thread"] is not gui_thread, "status() ran on the GUI thread"
    finally:
        dialog.Destroy()
        frame.Destroy()


def test_check_again_shows_checking_then_result(monkeypatch):
    set_language("en")
    release = threading.Event()
    calls = {"count": 0}

    def fake_describe(platform):
        calls["count"] += 1
        assert threading.current_thread() is not threading.main_thread()
        release.wait(timeout=10.0)
        return {
            "platform": "windows",
            "available": True,
            "source": "bundled",
            "running": True,
            "last_error": "",
        }

    monkeypatch.setattr(dialog_module, "describe_local_state", fake_describe)
    _app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    dialog = _make_dialog(frame, "windows")
    try:
        # Initial load is still in flight: Checking… is visible meanwhile.
        assert _pump_until(lambda: t("x11setup.checking") in dialog.local_body.GetLabel(), timeout=5.0)
        release.set()
        assert _pump_until(
            lambda: t("x11setup.windows_built_in").replace("✓ ", "") in dialog.local_body.GetLabel()
        )
        # Check again shows Checking… and then the refreshed result.
        release.clear()
        dialog.refresh()
        assert _pump_until(lambda: t("x11setup.checking") in dialog.local_body.GetLabel(), timeout=5.0)
        release.set()
        assert _pump_until(
            lambda: t("x11setup.windows_built_in").replace("✓ ", "") in dialog.local_body.GetLabel()
        )
        assert calls["count"] >= 2
    finally:
        release.set()
        dialog.Destroy()
        frame.Destroy()


def test_result_after_close_is_ignored(monkeypatch):
    set_language("en")
    release = threading.Event()

    def fake_describe(platform):
        release.wait(timeout=10.0)
        return {
            "platform": "windows",
            "available": True,
            "source": "installed",
            "running": False,
            "last_error": "",
        }

    monkeypatch.setattr(dialog_module, "describe_local_state", fake_describe)
    _app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    dialog = _make_dialog(frame, "windows")
    try:
        # A stale token arriving late must not touch the labels.
        stale_token = dialog._token + 100
        before = dialog.local_body.GetLabel()
        dialog._apply_state(
            {"platform": "windows", "available": True, "source": "installed", "running": True},
            stale_token,
        )
        wx.YieldIfNeeded()
        assert dialog.local_body.GetLabel() == before
        assert t("x11setup.source_installed") not in before
        # Closing while the worker is still reading must not crash and must
        # invalidate the in-flight result.
        dialog.Destroy()
        assert dialog._closed is True
        release.set()
        for _ in range(20):
            wx.YieldIfNeeded()
            time.sleep(0.05)
    finally:
        release.set()
        try:
            frame.Destroy()
        except Exception:
            pass


def test_linux_and_macos_bodies_have_status_and_steps(monkeypatch):
    set_language("en")
    canned = {
        "linux": {"platform": "linux", "display": None, "has_display": False, "has_xauth": True},
        "macos": {"platform": "macos", "display": None, "has_display": False, "has_xauth": False},
    }
    monkeypatch.setattr(
        dialog_module, "describe_local_state", lambda platform: dict(canned[platform])
    )
    _app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    try:
        linux = _make_dialog(frame, "linux")
        try:
            assert _pump_until(lambda: t("x11setup.linux_step_reconnect") in linux.local_body.GetLabel()), (
                linux.local_body.GetLabel()
            )
            body = linux.local_body.GetLabel()
            assert body.startswith(("✓", "✗"))
            assert "1. " in body and "2. " in body
        finally:
            linux.Destroy()
        macos = _make_dialog(frame, "macos")
        try:
            assert _pump_until(lambda: t("x11setup.macos_step1") in macos.local_body.GetLabel()), (
                macos.local_body.GetLabel()
            )
            body = macos.local_body.GetLabel()
            assert body.startswith(("✓", "✗"))
            assert "1. " in body
        finally:
            macos.Destroy()
    finally:
        frame.Destroy()


def test_failed_dialog_open_shows_error_box(monkeypatch, tmp_path):
    """A guide that fails to open shows a translated error box, not silence."""
    from hpc_gui.config import storage
    from hpc_gui.wx_connection_dialog import WxConnectionDialog

    set_language("en")
    _app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    monkeypatch.setenv("HPC_GUI_CONFIG_ROOT", str(tmp_path / "config"))
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    storage.save_config({"profiles": [], "settings": {}})
    dialog = WxConnectionDialog(frame, initial_profile={"name": "fixture"}, mode="add")
    try:
        calls: dict = {}

        def boom(_parent, **_kwargs):
            raise RuntimeError("no wx today")

        monkeypatch.setattr(
            "hpc_gui.wx_x11_setup_dialog.show_x11_setup_dialog", boom, raising=False
        )

        def fake_box(message, caption, style, parent):
            calls["message"] = message
            calls["caption"] = caption
            return wx.ID_OK

        monkeypatch.setattr(wx, "MessageBox", fake_box)
        dialog._on_x11_guide()
        assert calls.get("message") == t("x11setup.open_failed")
        assert calls.get("caption") == t("x11setup.title")
    finally:
        dialog.Destroy()
        frame.Destroy()


def test_windows_link_button_opens_vcxsrv_url(monkeypatch):
    _app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    dialog = _make_dialog(frame, "windows")
    try:
        calls: list[str] = []
        monkeypatch.setattr(wx, "LaunchDefaultBrowser", lambda url, _c=calls: _c.append(url) or True)
        assert dialog.open_download_page() is True
        assert calls == [VCXSRV_RELEASES_URL]
    finally:
        dialog.Destroy()
        frame.Destroy()


def test_macos_link_button_opens_xquartz_url(monkeypatch):
    _app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    dialog = _make_dialog(frame, "macos")
    try:
        calls: list[str] = []
        monkeypatch.setattr(wx, "LaunchDefaultBrowser", lambda url, _c=calls: _c.append(url) or True)
        assert dialog.open_download_page() is True
        assert calls == [XQUARTZ_URL]
    finally:
        dialog.Destroy()
        frame.Destroy()


def test_unknown_platform_shows_generic_line():
    from hpc_gui.wx_x11_setup_content import build_local_lines

    set_language("en")
    lines, details = build_local_lines("amiga", {}, t)
    assert details is None
    assert lines == [t("x11setup.unknown_state")]
