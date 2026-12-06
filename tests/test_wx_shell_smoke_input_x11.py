"""X11 packaged-smoke input must stay inside a verified unlocked window."""

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

from hpc_gui import wx_shell_smoke_input_x11 as smoke_x11


class _WebView:
    def IsShownOnScreen(self):
        return True

    def GetClientSize(self):
        return SimpleNamespace(width=800, height=600)

    def ClientToScreen(self, point):
        return SimpleNamespace(x=point.x + 100, y=point.y + 200)


def _panel():
    return SimpleNamespace(_webview=_WebView())


def _wx():
    return SimpleNamespace(
        Point=lambda x, y: SimpleNamespace(x=x, y=y),
        Yield=lambda: None,
    )


def _result(returncode=0, stdout=""):
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr="")


def _install_application_hit_path(monkeypatch):
    monkeypatch.setattr(
        smoke_x11,
        "_x11_pointer_hit_path",
        lambda *_args: [42002, 42001],
    )


def test_packaged_smoke_routes_x11_through_guarded_input():
    source = (
        Path(__file__).parents[1] / "src/hpc_gui/wx_shell_packaged_smoke.py"
    ).read_text(encoding="utf-8")
    assert 'os.environ.get("GDK_BACKEND", "").lower() == "x11"' in source
    assert "activate_own_x11_frame(diagnostic)" in source
    assert "send_x11_smoke_text(" in source


def test_activation_targets_only_own_process_and_checks_active_window(monkeypatch):
    calls = []
    monkeypatch.setattr(smoke_x11.shutil, "which", lambda _name: "/usr/bin/xdotool")

    def run(args, **_kwargs):
        calls.append(args[1:])
        if args[1] == "search":
            assert args[2:] == ["--onlyvisible", "--pid", str(os.getpid())]
            return _result(stdout="42001\n")
        if args[1] == "getactivewindow":
            return _result(stdout="42001\n")
        return _result()

    monkeypatch.setattr(smoke_x11.subprocess, "run", run)
    diagnostic = {}

    assert smoke_x11.activate_own_x11_frame(diagnostic) is True
    assert diagnostic["foreground_matches_frame"] is True
    assert diagnostic["foreground_window_id"] == "42001"
    assert ["windowfocus", "--sync", "42001"] in calls


def test_locked_desktop_fails_before_pointer_or_keyboard_input(monkeypatch):
    calls = []
    monkeypatch.setattr(smoke_x11.shutil, "which", lambda _name: "/usr/bin/xdotool")
    monkeypatch.setattr(smoke_x11.subprocess, "run", lambda args, **_kw: calls.append(args) or _result())
    monkeypatch.setattr(
        smoke_x11.wx_shell_smoke_x11_guard,
        "verify_desktop_unlocked",
        lambda diagnostic, stage: diagnostic.update(desktop_lock_state="locked") or False,
    )
    diagnostic = {"foreground_window_id": "42001"}

    sent, error = smoke_x11.send_x11_smoke_text(diagnostic, "echo marker", _panel(), _wx())

    assert sent is False
    assert error == "keyboard_input:desktop_locked"
    assert calls == []


def test_pointer_mismatch_prevents_click_and_typing(monkeypatch):
    calls = []
    monkeypatch.setattr(smoke_x11.shutil, "which", lambda _name: "/usr/bin/xdotool")
    monkeypatch.setattr(
        smoke_x11.wx_shell_smoke_x11_guard,
        "verify_desktop_unlocked",
        lambda *_args: True,
    )

    def run(args, **_kwargs):
        calls.append(args[1:])
        if args[1] == "getactivewindow":
            return _result(stdout="42001\n")
        if args[1] == "getmouselocation":
            return _result(stdout="X=901\nY=701\nWINDOW=42002\n")
        if args[1] == "getwindowpid":
            return _result(stdout=f"{os.getpid()}\n")
        return _result()

    monkeypatch.setattr(smoke_x11.subprocess, "run", run)
    diagnostic = {"foreground_window_id": "42001"}

    sent, error = smoke_x11.send_x11_smoke_text(diagnostic, "echo marker", _panel(), _wx())

    assert sent is False
    assert error == "keyboard_input:terminal_pointer_position_mismatch"
    assert not any(call[0] in {"click", "type", "key"} for call in calls)


def test_lock_after_click_prevents_type_and_return(monkeypatch):
    calls = []
    lock_results = iter((True, True, False))
    _install_application_hit_path(monkeypatch)
    monkeypatch.setattr(smoke_x11.shutil, "which", lambda _name: "/usr/bin/xdotool")
    monkeypatch.setattr(
        smoke_x11.wx_shell_smoke_x11_guard,
        "verify_desktop_unlocked",
        lambda diagnostic, stage: (
            True
            if next(lock_results)
            else diagnostic.update(
                desktop_lock_state="locked",
                desktop_lock_check_stage=stage,
            ) or False
        ),
    )

    def run(args, **_kwargs):
        calls.append(args[1:])
        if args[1] == "getactivewindow":
            return _result(stdout="42001\n")
        if args[1] == "getmouselocation":
            return _result(stdout="X=500\nY=500\nWINDOW=42002\n")
        if args[1] == "getwindowpid":
            return _result(stdout=f"{os.getpid()}\n")
        return _result()

    monkeypatch.setattr(smoke_x11.subprocess, "run", run)
    diagnostic = {"foreground_window_id": "42001"}

    sent, error = smoke_x11.send_x11_smoke_text(diagnostic, "echo marker", _panel(), _wx())

    assert sent is False
    assert error == "keyboard_input:desktop_locked"
    assert diagnostic["desktop_lock_check_stage"] == "before_type"
    assert any(call[0] == "click" for call in calls)
    assert not any(call[0] in {"type", "key"} for call in calls)


def test_foreground_loss_after_typing_prevents_return(monkeypatch):
    calls = []
    active_results = iter(("42001\n", "42001\n", "42001\n", "42001\n", "42002\n"))
    _install_application_hit_path(monkeypatch)
    monkeypatch.setattr(smoke_x11.shutil, "which", lambda _name: "/usr/bin/xdotool")
    monkeypatch.setattr(
        smoke_x11.wx_shell_smoke_x11_guard,
        "verify_desktop_unlocked",
        lambda *_args: True,
    )

    def run(args, **_kwargs):
        calls.append(args[1:])
        if args[1] == "getactivewindow":
            return _result(stdout=next(active_results))
        if args[1] == "getmouselocation":
            return _result(stdout="X=500\nY=500\nWINDOW=42002\n")
        if args[1] == "getwindowpid":
            return _result(stdout=f"{os.getpid()}\n")
        return _result()

    monkeypatch.setattr(smoke_x11.subprocess, "run", run)
    diagnostic = {"foreground_window_id": "42001"}

    sent, error = smoke_x11.send_x11_smoke_text(diagnostic, "echo marker", _panel(), _wx())

    assert sent is False
    assert error == "keyboard_input:foreground_lost_after_type"
    assert any(call[0] == "type" for call in calls)
    assert not any(call[0] == "key" for call in calls)
