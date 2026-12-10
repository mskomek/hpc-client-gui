"""Native wx wrapper identity checks for Jobs workspace teardown."""

from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock

from hpc_gui.jobs import workspace_lifecycle as lifecycle_module


class _WindowWrapper:
    def __init__(self, handle):
        self.handle = handle

    def GetHandle(self):
        return self.handle


def _controller(host):
    browser = SimpleNamespace(_wx_host_close=Mock())
    timer = SimpleNamespace(Stop=Mock())
    state = {
        "closed": False,
        "files_browser_closed": False,
        "outputs_pending_generations": set(),
        "followers": {},
    }
    controller = lifecycle_module.JobsWorkspaceLifecycle.__new__(
        lifecycle_module.JobsWorkspaceLifecycle
    )
    controller.bindings = SimpleNamespace(
        host=host,
        state=state,
        state_lock=RLock(),
        files_browser=browser,
        timer=timer,
        refresh_labels=lambda: None,
    )
    return controller, state, browser, timer


def test_destroy_matches_a_distinct_wrapper_for_same_native_window(monkeypatch):
    monkeypatch.setattr(lifecycle_module, "unsubscribe_language_change", lambda _cb: None)
    controller, state, browser, timer = _controller(_WindowWrapper(123))
    event = SimpleNamespace(GetEventObject=lambda: _WindowWrapper(123), Skip=Mock())

    controller.on_destroy(event)

    assert state["closed"] is True
    assert state["files_browser_closed"] is True
    browser._wx_host_close.assert_called_once_with()
    timer.Stop.assert_called_once_with()
    event.Skip.assert_called_once_with()


def test_destroy_ignores_a_different_native_window(monkeypatch):
    monkeypatch.setattr(lifecycle_module, "unsubscribe_language_change", lambda _cb: None)
    controller, state, browser, timer = _controller(_WindowWrapper(123))
    event = SimpleNamespace(GetEventObject=lambda: _WindowWrapper(456), Skip=Mock())

    controller.on_destroy(event)

    assert state["closed"] is False
    assert state["files_browser_closed"] is False
    browser._wx_host_close.assert_not_called()
    timer.Stop.assert_not_called()
    event.Skip.assert_called_once_with()


def _identified(host_id, handle):
    window = _WindowWrapper(handle)
    window.GetId = lambda: host_id
    return window


def test_destroy_of_dying_toplevel_matches_by_window_id(monkeypatch):
    """wxGTK sends a bare TopLevelWindow wrapper with no handle while dying."""
    monkeypatch.setattr(lifecycle_module, "unsubscribe_language_change", lambda _cb: None)
    controller, state, browser, timer = _controller(_identified(-31000, 123))
    controller._host_id = lifecycle_module._window_id(controller.bindings.host)
    event = SimpleNamespace(
        GetId=lambda: -31000, GetEventObject=lambda: _WindowWrapper(0), Skip=Mock(),
    )

    controller.on_destroy(event)

    assert state["closed"] is True
    timer.Stop.assert_called_once_with()


def test_destroy_of_a_child_window_keeps_the_workspace(monkeypatch):
    monkeypatch.setattr(lifecycle_module, "unsubscribe_language_change", lambda _cb: None)
    controller, state, browser, timer = _controller(_identified(-31000, 123))
    controller._host_id = lifecycle_module._window_id(controller.bindings.host)
    event = SimpleNamespace(
        GetId=lambda: -31007, GetEventObject=lambda: _WindowWrapper(123), Skip=Mock(),
    )

    controller.on_destroy(event)

    assert state["closed"] is False
    timer.Stop.assert_not_called()
