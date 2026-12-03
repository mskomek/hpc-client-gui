"""Bounded wx and asynchronous WebView focus observations."""

from __future__ import annotations

import time


def read_terminal_diagnostics(panel, wx_module, timeout=0.5):
    """Request fresh metadata and pump events for a bounded interval."""
    request = panel.request_terminal_diagnostics()
    if request is None:
        return None
    deadline = time.monotonic() + timeout
    while True:
        result = panel.poll_terminal_diagnostics(request)
        if result is not None:
            return result
        if time.monotonic() >= deadline:
            return None
        wx_module.Yield()
        time.sleep(0.025)


def wx_focus_diagnostic(panel, wx_module):
    focus = wx_module.Window.FindFocus()
    focus_parent = focus
    while focus_parent is not None and focus_parent is not panel:
        focus_parent = focus_parent.GetParent()
    diagnostic = {
        "wx_focus_type": type(focus).__name__ if focus else None,
        "wx_focus_within_terminal_panel": focus_parent is panel,
    }
    try:
        result = read_terminal_diagnostics(panel, wx_module)
        diagnostic["webview_dom_focus"] = result["focus"] if result else None
        if result is None:
            diagnostic["webview_dom_focus_readback"] = "unavailable"
    except Exception as exc:
        diagnostic["webview_focus_error"] = type(exc).__name__
    return diagnostic


def wait_for_xterm_dom_focus(panel, wx_module):
    """Require fresh DOM focus proof within the existing one-second budget."""
    deadline = time.monotonic() + 1.0
    while time.monotonic() < deadline:
        try:
            result = read_terminal_diagnostics(
                panel, wx_module, timeout=min(0.25, max(0, deadline - time.monotonic()))
            )
        except Exception:
            return None
        focus = result["focus"] if result else None
        if isinstance(focus, dict) and focus.get("insideTerminal") is True:
            return focus
        wx_module.Yield()
        time.sleep(0.025)
    return None
