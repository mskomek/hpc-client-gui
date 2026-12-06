from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from hpc_gui import wx_shell_smoke_input_macos as smoke_macos


class _Frame:
    def __init__(self, active: bool):
        self.active = active
        self.raise_count = 0

    def Raise(self):
        self.raise_count += 1

    def IsActive(self):
        return self.active


class _Panel:
    def __init__(self):
        self.focus_count = 0
        self._webview = None

    def hpc_focus(self):
        self.focus_count += 1


class _Keyboard:
    def __init__(self):
        self.events = []
        self.mouse_moves = []
        self.mouse_clicks = []

    def Char(self, keycode, modifiers=0):
        self.events.append((keycode, modifiers))
        return True

    def MouseMove(self, point):
        self.mouse_moves.append(point)
        return True

    def MouseClick(self, button):
        self.mouse_clicks.append(button)
        return True


class _Wx:
    MOD_NONE = 0
    MOD_SHIFT = 1
    WXK_RETURN = 13
    MOUSE_BTN_LEFT = 1

    def __init__(self, frame):
        self.frame = frame
        self.keyboard = _Keyboard()
        self.simulator_created = False

    def Yield(self):
        pass

    def MilliSleep(self, _milliseconds):
        pass

    def UIActionSimulator(self):
        self.simulator_created = True
        return self.keyboard

    @staticmethod
    def Point(x, y):
        return SimpleNamespace(x=x, y=y)


def test_macos_activation_and_active_frame_allow_input(monkeypatch):
    frame = _Frame(active=True)
    panel = _Panel()
    wx = _Wx(frame)
    monkeypatch.setattr(
        smoke_macos,
        "request_macos_application_activation",
        lambda: (True, "NSApplication.activate", None, {"before": 0, "after": 0}),
    )
    monkeypatch.setattr(
        smoke_macos,
        "wait_for_xterm_dom_focus",
        lambda _panel, _wx: {"insideTerminal": True},
    )

    sent, error, diagnostic = smoke_macos.send_macos_smoke_text(
        frame, panel, wx, "echo PACKAGED-PTY", timeout_s=0
    )

    assert sent and error is None
    assert diagnostic["foreground_request_accepted"] is True
    assert diagnostic["activation_policy"] == {"before": 0, "after": 0}
    assert diagnostic["foreground_matches_frame"] is True
    assert diagnostic["webview_dom_focus"] == {"insideTerminal": True}
    assert frame.raise_count == 1 and panel.focus_count == 1
    assert wx.simulator_created
    assert len(wx.keyboard.events) == len("echo PACKAGED-PTY") + 1


@pytest.mark.parametrize(
    "activation,active",
    [((False, "NSApplication.activate", "request denied", None), True),
     ((True, "NSApplication.activate", None, {"before": 0, "after": 0}), False)],
)
def test_macos_unverified_foreground_never_sends_input(monkeypatch, activation, active):
    frame = _Frame(active=active)
    panel = _Panel()
    wx = _Wx(frame)
    monkeypatch.setattr(smoke_macos, "request_macos_application_activation", lambda: activation)

    sent, error, diagnostic = smoke_macos.send_macos_smoke_text(
        frame, panel, wx, "echo PACKAGED-PTY", timeout_s=0
    )

    assert not sent
    assert error == "keyboard_input:foreground_not_confirmed"
    assert not wx.simulator_created
    assert not diagnostic["foreground_matches_frame"]


def test_macos_input_clicks_terminal_and_waits_for_dom_focus(monkeypatch):
    frame = _Frame(active=True)
    panel = _Panel()
    panel._webview = SimpleNamespace(
        GetClientSize=lambda: SimpleNamespace(width=100, height=60),
        ClientToScreen=lambda point: SimpleNamespace(x=point.x + 10, y=point.y + 20),
    )
    wx = _Wx(frame)
    focus_results = iter((None, {"insideTerminal": True}))
    monkeypatch.setattr(
        smoke_macos,
        "request_macos_application_activation",
        lambda: (True, "NSApplication.activate", None, {"before": 0, "after": 0}),
    )
    monkeypatch.setattr(
        smoke_macos,
        "wait_for_xterm_dom_focus",
        lambda _panel, _wx: next(focus_results),
    )

    sent, error, diagnostic = smoke_macos.send_macos_smoke_text(
        frame, panel, wx, "echo PACKAGED-PTY", timeout_s=0
    )

    assert sent and error is None
    assert wx.keyboard.mouse_moves == [SimpleNamespace(x=60, y=50)]
    assert wx.keyboard.mouse_clicks == [wx.MOUSE_BTN_LEFT]
    assert diagnostic["terminal_focus_click"] == "sent"
    assert diagnostic["webview_dom_focus_readback"] == "confirmed"
    assert panel.focus_count == 2


def test_macos_input_can_be_sent_after_click_when_dom_focus_readback_is_unavailable(
    monkeypatch,
):
    frame = _Frame(active=True)
    panel = _Panel()
    panel._webview = SimpleNamespace(
        GetClientSize=lambda: SimpleNamespace(width=100, height=60),
        ClientToScreen=lambda point: point,
    )
    wx = _Wx(frame)
    monkeypatch.setattr(
        smoke_macos,
        "request_macos_application_activation",
        lambda: (True, "NSApplication.activate", None, {"before": 0, "after": 0}),
    )
    monkeypatch.setattr(smoke_macos, "wait_for_xterm_dom_focus", lambda *_args: None)

    sent, error, diagnostic = smoke_macos.send_macos_smoke_text(
        frame, panel, wx, "echo PACKAGED-PTY", timeout_s=0
    )

    assert sent and error is None
    assert len(wx.keyboard.events) == len("echo PACKAGED-PTY") + 1
    assert diagnostic["webview_dom_focus_readback"] == "not-confirmed"


def test_macos_smoke_reports_native_input_environment(monkeypatch):
    frame = _Frame(active=True)
    panel = _Panel()
    wx = _Wx(frame)
    monkeypatch.setattr(
        smoke_macos,
        "request_macos_application_activation",
        lambda: (True, "LaunchServices.open", None, {"before": 0, "after": 0}),
    )
    monkeypatch.setattr(
        smoke_macos,
        "macos_input_capabilities",
        lambda: {
            "available": True,
            "accessibility_trusted": False,
            "post_event_access": False,
            "listen_event_access": False,
        },
    )
    monkeypatch.setattr(
        smoke_macos,
        "wait_for_xterm_dom_focus",
        lambda *_args: {"insideTerminal": True},
    )

    sent, error, diagnostic = smoke_macos.send_macos_smoke_text(
        frame, panel, wx, "echo PACKAGED-PTY", timeout_s=0
    )

    assert sent and error is None
    assert diagnostic["native_input_environment"] == "BLOCKED_ENV"
    assert diagnostic["desktop_input_capabilities"]["listen_event_access"] is False


def test_macos_input_fails_when_terminal_focus_click_cannot_be_sent(monkeypatch):
    frame = _Frame(active=True)
    panel = _Panel()
    wx = _Wx(frame)
    monkeypatch.setattr(
        smoke_macos,
        "request_macos_application_activation",
        lambda: (True, "NSApplication.activate", None, {"before": 0, "after": 0}),
    )
    monkeypatch.setattr(smoke_macos, "wait_for_xterm_dom_focus", lambda *_args: None)
    monkeypatch.setattr(
        smoke_macos,
        "_click_terminal_to_focus",
        lambda *_args: (False, "webview_unavailable"),
    )

    sent, error, diagnostic = smoke_macos.send_macos_smoke_text(
        frame, panel, wx, "echo PACKAGED-PTY", timeout_s=0
    )

    assert not sent
    assert error == "keyboard_input:terminal_focus_click_failed"
    assert not wx.keyboard.events
    assert diagnostic["terminal_focus_click"] == "failed"


@pytest.mark.parametrize("policy,expected_after,changed", [(0, 0, False), (1, 0, True), (2, 0, True)])
def test_macos_activation_policy_is_regular_before_activation(
    monkeypatch, policy, expected_after, changed
):
    calls = []

    def send(_objc, _receiver, selector, _result_type, argument_types=(), arguments=()):
        calls.append(selector)
        if selector == "activationPolicy":
            return policy
        if selector == "setActivationPolicy:":
            assert argument_types
            assert arguments == (0,)
            return True
        raise AssertionError(f"unexpected selector: {selector}")

    monkeypatch.setattr(smoke_macos, "_send_message", send)

    result = smoke_macos._ensure_regular_activation_policy(object(), object())

    assert result == {"before": policy, "after": expected_after}
    assert ("setActivationPolicy:" in calls) is changed


def test_macos_failed_activation_policy_change_is_rejected(monkeypatch):
    def send(_objc, _receiver, selector, _result_type, argument_types=(), arguments=()):
        if selector == "activationPolicy":
            return 2
        if selector == "setActivationPolicy:":
            return False
        raise AssertionError(f"unexpected selector: {selector}")

    monkeypatch.setattr(smoke_macos, "_send_message", send)

    with pytest.raises(RuntimeError, match="could not become regular"):
        smoke_macos._ensure_regular_activation_policy(object(), object())


def test_macos_github_actions_activation_uses_launch_services(monkeypatch):
    bundle = Path("/tmp/HPC Client GUI.app")
    calls = []

    monkeypatch.setattr(smoke_macos, "_macos_application_bundle", lambda: bundle)
    monkeypatch.setattr(
        smoke_macos.subprocess,
        "run",
        lambda *args, **kwargs: calls.append((args, kwargs)) or SimpleNamespace(returncode=0),
    )

    method = smoke_macos._request_launch_services_activation()

    assert method == "LaunchServices.open"
    assert calls == [
        ((["/usr/bin/open", "-a", str(bundle)],), {
            "check": False,
            "capture_output": True,
            "text": True,
            "timeout": 10,
        })
    ]


def test_macos_github_actions_requests_launch_services_for_current_app(monkeypatch):
    calls = []

    class _ObjC:
        @staticmethod
        def objc_getClass(_name):
            return 1

        @staticmethod
        def sel_registerName(_name):
            return 1

    objc = _ObjC()

    def send(_objc, _receiver, selector, _result_type, argument_types=(), arguments=()):
        calls.append(selector)
        if selector == "sharedApplication":
            return 2
        if selector == "activationPolicy":
            return 0
        raise AssertionError(f"unexpected selector: {selector}")

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(smoke_macos.ctypes, "CDLL", lambda _path: objc)
    monkeypatch.setattr(smoke_macos, "_send_message", send)
    monkeypatch.setattr(
        smoke_macos,
        "_request_launch_services_activation",
        lambda: "LaunchServices.open",
    )

    accepted, method, error, policy = smoke_macos.request_macos_application_activation()

    assert accepted and error is None
    assert method == "LaunchServices.open"
    assert policy == {"before": 0, "after": 0}
    assert calls == ["sharedApplication", "activationPolicy"]


def test_macos_launch_services_activation_failure_is_reported(monkeypatch):
    monkeypatch.setattr(smoke_macos, "_macos_application_bundle", lambda: Path("/tmp/App.app"))
    monkeypatch.setattr(
        smoke_macos.subprocess,
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(returncode=1),
    )

    with pytest.raises(RuntimeError, match="Launch Services activation failed"):
        smoke_macos._request_launch_services_activation()
