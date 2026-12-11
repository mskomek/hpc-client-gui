from __future__ import annotations

import pytest

from hpc_gui.wx_terminal_webview_io import TerminalIOMixin


pytestmark = pytest.mark.unit


class _WebView:
    def __init__(self, events):
        self.events = events

    def SetFocus(self):
        self.events.append("native-focus")


class _Panel(TerminalIOMixin):
    def __init__(self):
        self._closed = False
        self._is_parity = True
        self.events = []
        self._webview = _WebView(self.events)

    def _run_js(self, _script):
        self.events.append("xterm-focus")


def test_terminal_focus_sets_native_webview_before_xterm_dom():
    panel = _Panel()

    panel.hpc_focus()

    assert panel.events == ["native-focus", "xterm-focus"]
