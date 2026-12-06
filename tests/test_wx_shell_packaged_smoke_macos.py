from __future__ import annotations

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

    def hpc_focus(self):
        self.focus_count += 1


class _Keyboard:
    def __init__(self):
        self.events = []

    def Char(self, keycode, modifiers=0):
        self.events.append((keycode, modifiers))
        return True


class _Wx:
    MOD_NONE = 0
    MOD_SHIFT = 1
    WXK_RETURN = 13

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


def test_macos_activation_and_active_frame_allow_input(monkeypatch):
    frame = _Frame(active=True)
    panel = _Panel()
    wx = _Wx(frame)
    monkeypatch.setattr(
        smoke_macos,
        "request_macos_application_activation",
        lambda: (True, "NSApplication.activate", None, {"before": 0, "after": 0}),
    )

    sent, error, diagnostic = smoke_macos.send_macos_smoke_text(
        frame, panel, wx, "echo PACKAGED-PTY", timeout_s=0
    )

    assert sent and error is None
    assert diagnostic["foreground_request_accepted"] is True
    assert diagnostic["activation_policy"] == {"before": 0, "after": 0}
    assert diagnostic["foreground_matches_frame"] is True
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
