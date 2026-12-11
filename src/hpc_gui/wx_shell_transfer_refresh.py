"""Reload the shell's file panes once a transfer batch has finished (F15)."""

from __future__ import annotations


def _remote_browsers(session_state):
    browsers = [session_state.get("_embedded_remote_files_panel")]
    directories = session_state.get("_embedded_directories_panel")
    controls = getattr(directories, "_wx_dirs_controls", None) or {}
    browsers.extend(controls.get(name) for name in ("scratch", "home"))
    return [browser for browser in browsers if browser is not None]


def _alive(window) -> bool:
    try:
        return bool(window) and not window.IsBeingDeleted()
    except Exception:
        return False


def refresh_file_panes(session_state) -> int:
    """Reload the local and remote listings shown in Files and Directories.

    Runs on the UI thread. Returns how many panes were asked to reload.
    """
    refreshed = 0
    local = session_state.get("_embedded_local_files_panel")
    refresh_local = getattr(local, "_wx_local_refresh", None)
    if callable(refresh_local) and _alive(local):
        try:
            refresh_local()
            refreshed += 1
        except Exception:
            pass
    for browser in _remote_browsers(session_state):
        controls = getattr(browser, "_wx_remote_controls", None) or {}
        load = controls.get("load")
        if not callable(load) or not _alive(browser):
            continue
        try:
            invalidate = controls.get("invalidate_cache")
            if callable(invalidate):
                invalidate()
            # A pane whose directory vanished reports inline, never a modal.
            load(on_error=lambda _error: None)
            refreshed += 1
        except Exception:
            pass
    return refreshed


def schedule_file_pane_refresh(session_state, *, wx_module=None) -> None:
    """Queue :func:`refresh_file_panes` from any thread."""
    try:
        wx = wx_module
        if wx is None:
            import wx
        if wx.GetApp() is None:
            return
        wx.CallAfter(refresh_file_panes, session_state)
    except Exception:
        pass


__all__ = ["refresh_file_panes", "schedule_file_pane_refresh"]
