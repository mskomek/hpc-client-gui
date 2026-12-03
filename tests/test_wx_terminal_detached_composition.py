"""Shared detached-terminal window ownership contracts."""

from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

from hpc_gui import wx_terminal_detached as detached


class _Event:
    def __init__(self, window):
        self.window = window
        self.skipped = False

    def GetId(self):
        return self.window.GetId()

    def Skip(self):
        self.skipped = True


class _Frame:
    next_id = 1
    top_levels = []

    def __init__(self, parent, **_kwargs):
        self.parent = parent
        self.handlers = {}
        self.id = self.next_id
        type(self).next_id += 1
        type(self).top_levels.append(self)

    def GetId(self):
        return self.id

    def GetParent(self):
        return self.parent

    def Bind(self, event_type, callback):
        self.handlers[event_type] = callback

    def SetSizer(self, _sizer):
        pass

    def SetTitle(self, _title):
        pass

    def Show(self):
        self.shown = True

    def Destroy(self):
        handler = self.handlers.get("destroy")
        if handler:
            handler(_Event(self))
        if self in self.top_levels:
            self.top_levels.remove(self)
        return True


class _Panel:
    def __init__(self, ssh, listeners, timers, delivered):
        self._wx_terminal_controls = {"kind": "renderer"}
        self.closed = False
        self.callback = lambda data: delivered.append(data) if not self.closed else None
        ssh._wx_output_subscribers.append(self.callback)
        listeners.add(self.callback)
        self.timer = SimpleNamespace(stops=0, Stop=lambda: setattr(self.timer, "stops", self.timer.stops + 1))
        timers.append(self.timer)
        self._wx_terminal_close = self.close

    def close(self):
        if self.closed:
            return
        self.closed = True
        self._ssh._wx_output_subscribers.remove(self.callback)
        self._listeners.discard(self.callback)
        self.timer.Stop()


class _Lifecycle:
    def __init__(self):
        self.cleanups = []

    def register_cleanup(self, callback):
        self.cleanups.append(callback)

    def unregister_cleanup(self, callback):
        if callback in self.cleanups:
            self.cleanups.remove(callback)


def _wx(monkeypatch):
    _Frame.next_id = 1
    _Frame.top_levels = []
    wx = SimpleNamespace(
        Frame=_Frame,
        BoxSizer=lambda _orientation: SimpleNamespace(Add=lambda *_args: None),
        VERTICAL=1,
        EXPAND=2,
        EVT_CLOSE="close",
        EVT_WINDOW_DESTROY="destroy",
        ID_OK=1,
        ID_CANCEL=0,
        OK=1,
        ICON_WARNING=2,
        MessageBox=lambda *_args: None,
        GetTopLevelWindows=lambda: list(_Frame.top_levels),
    )
    monkeypatch.setitem(sys.modules, "wx", wx)
    return wx


@pytest.mark.parametrize("renderer", ["text", "webview"])
def test_repeated_open_close_releases_each_renderer_once(monkeypatch, renderer):
    _wx(monkeypatch)
    listeners = set()
    frame_listeners = set()
    monkeypatch.setattr(detached, "subscribe_language_change", lambda callback: frame_listeners.add(callback))
    monkeypatch.setattr(detached, "unsubscribe_language_change", lambda callback: frame_listeners.discard(callback))
    ssh = SimpleNamespace(_wx_output_subscribers=[])
    parent = SimpleNamespace()
    timers = []
    delivered = []
    lifecycle = _Lifecycle()
    panels = []

    def build_panel(_frame, *, ssh, **_kwargs):
        panel = _Panel(ssh, listeners, timers, delivered)
        panel.renderer = renderer
        panel._ssh = ssh
        panel._listeners = listeners
        panels.append(panel)
        return panel

    for _ in range(4):
        assert detached.show_detached_terminal(
            parent,
            ssh=ssh,
            send_input=None,
            resize_pty=None,
            lifecycle=lifecycle,
            build_panel=build_panel,
        ) == 1
        frame = _Frame.top_levels[-1]
        panel = frame._wx_terminal_panel
        assert len(ssh._wx_output_subscribers) == 1
        assert len(listeners) == 1
        assert len(frame_listeners) == 1
        assert len(lifecycle.cleanups) == 1
        panel.callback("before-close")
        frame.Destroy()
        panel.callback("after-close")
        assert ssh._wx_output_subscribers == []
        assert listeners == set()
        assert frame_listeners == set()
        assert lifecycle.cleanups == []
        assert panel.timer.stops == 1

    assert delivered == ["before-close"] * 4
    assert all(panel.closed for panel in panels)
    assert len(timers) == 4


def test_close_session_terminals_matches_shell_and_generation_with_reused_ssh(monkeypatch):
    _wx(monkeypatch)
    monkeypatch.setattr(detached, "subscribe_language_change", lambda _callback: None)
    monkeypatch.setattr(detached, "unsubscribe_language_change", lambda _callback: None)
    ssh = SimpleNamespace(_wx_output_subscribers=[])
    shell = object()
    other_shell = object()
    old_session = {"ssh": ssh}
    new_session = {"ssh": ssh}
    lifecycle = _Lifecycle()
    panels = []

    def build_panel(_frame, *, ssh, **_kwargs):
        panel = SimpleNamespace(_wx_terminal_controls={}, closed=False)
        panel._wx_terminal_close = lambda: setattr(panel, "closed", True)
        panels.append(panel)
        return panel

    for owner_shell, owner, generation in (
        (shell, old_session, 10),
        (shell, new_session, 11),
        (shell, old_session, 11),
        (other_shell, old_session, 10),
    ):
        detached.show_detached_terminal(
            owner_shell,
            ssh=ssh,
            send_input=None,
            resize_pty=None,
            lifecycle=lifecycle,
            build_panel=build_panel,
            session_owner=owner,
            session_generation=generation,
        )

    detached.close_session_terminals(
        shell, ssh, session_owner=old_session, session_generation=10
    )

    assert [panel.closed for panel in panels] == [True, False, False, False]
    assert len(lifecycle.cleanups) == 3


def test_window_close_and_native_destroy_share_one_cleanup(monkeypatch):
    _wx(monkeypatch)
    calls = []
    monkeypatch.setattr(detached, "subscribe_language_change", lambda _callback: None)
    monkeypatch.setattr(detached, "unsubscribe_language_change", lambda _callback: None)
    lifecycle = _Lifecycle()

    def build_panel(_frame, **_kwargs):
        return SimpleNamespace(
            _wx_terminal_controls={},
            _wx_terminal_close=lambda: calls.append("panel-close"),
        )

    detached.show_detached_terminal(
        object(), ssh=object(), send_input=None, resize_pty=None,
        lifecycle=lifecycle, build_panel=build_panel,
    )
    frame = _Frame.top_levels[-1]
    frame.handlers["close"](None)
    frame.Destroy()

    assert calls == ["panel-close"]
    assert lifecycle.cleanups == []


@pytest.mark.parametrize("entrypoint", ["text", "webview"])
def test_public_terminal_compositions_use_shared_frame_owner(monkeypatch, entrypoint):
    from hpc_gui import wx_terminal, wx_terminal_webview_composition

    ssh = SimpleNamespace(send_shell_input=lambda _data: True, resize_shell_pty=lambda *_: None)
    lifecycle = _Lifecycle()
    observed = {}

    def route(parent, **kwargs):
        observed["parent"] = parent
        observed["lifecycle"] = kwargs["lifecycle"]
        observed["panel"] = kwargs["build_panel"](
            parent,
            ssh=ssh,
            send_input=ssh.send_shell_input,
            resize_pty=ssh.resize_shell_pty,
        )
        return 1

    panel = SimpleNamespace(_wx_terminal_controls={})
    parent = SimpleNamespace()
    if entrypoint == "text":
        monkeypatch.setattr(wx_terminal, "show_detached_terminal", route)
        monkeypatch.setattr(
            wx_terminal,
            "build_terminal_panel",
            lambda _parent, **kwargs: observed.update(builder_lifecycle=kwargs["lifecycle"]) or panel,
        )
        assert wx_terminal.show_terminal(parent, ssh=ssh, lifecycle=lifecycle) == 1
    else:
        monkeypatch.setattr(wx_terminal_webview_composition, "show_detached_terminal", route)
        monkeypatch.setattr(
            wx_terminal_webview_composition,
            "build_terminal_panel",
            lambda _parent, **kwargs: observed.update(builder_lifecycle=kwargs["lifecycle"]) or panel,
        )
        assert wx_terminal_webview_composition.show_terminal(
            parent, ssh=ssh, lifecycle=lifecycle,
            panel_type=object, is_available=lambda: True,
        ) == 1

    assert observed["parent"] is parent
    assert observed["lifecycle"] is lifecycle
    assert observed["builder_lifecycle"] is None
    assert observed["panel"] is panel
