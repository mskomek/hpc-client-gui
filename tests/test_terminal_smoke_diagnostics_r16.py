"""R16 smoke acceptance must distinguish absent diagnostics from positive proof."""
from unittest.mock import Mock

from hpc_gui.wx_shell_smoke_terminal_finish import verify_reconnect_readback
from hpc_gui.wx_terminal_diagnostics import TerminalDiagnosticsMixin


def test_reconnect_readback_requires_fresh_rendered_marker():
    verify = verify_reconnect_readback
    assert verify(None, "fresh", "stale") is None
    assert verify("", "fresh", "stale") is None
    assert verify("old buffer only", "fresh", "stale") is None
    assert verify("fresh and stale", "fresh", "stale") is False
    assert verify("fresh", "fresh", "stale") is True


class Panel(TerminalDiagnosticsMixin):
    def __init__(self):
        self._generation = 2
        self._closed = False
        self._ready = self._is_parity = True
        self._webview = object()
        self._run_js = Mock(return_value=True)


def test_diagnostics_reject_old_owner_and_invalid_response():
    panel = Panel()
    first = panel.request_terminal_diagnostics()
    second = panel.request_terminal_diagnostics()
    def deliver(request, focus=True):
        panel._accept_terminal_diagnostics({
            "request": request, "focus": {"insideTerminal": focus},
            "inputEvents": {"keydown": 1, "beforeinput": 0, "input": 1},
        })
    deliver(first)
    assert panel.poll_terminal_diagnostics(second) is None
    deliver(second, "true")
    assert panel.poll_terminal_diagnostics(second) is None
    deliver(second)
    assert panel.poll_terminal_diagnostics(second)["focus"]["insideTerminal"] is True
    panel._generation += 1
    assert panel.poll_terminal_diagnostics(second) is None
    third = panel.request_terminal_diagnostics()
    deliver(third)
    panel._closed = True
    assert panel.poll_terminal_diagnostics(third) is None


def test_rejected_diagnostic_dispatch_is_not_pending_success():
    panel = Panel()
    panel._run_js.return_value = False
    assert panel.request_terminal_diagnostics() is None
    assert panel.poll_terminal_diagnostics(None) is None


def test_diagnostic_payload_excludes_unexpected_data():
    panel = Panel()
    request = panel.request_terminal_diagnostics()
    panel._accept_terminal_diagnostics({
        "request": request, "focus": {"insideTerminal": True, "content": "private"},
        "inputEvents": {"keydown": 1, "beforeinput": 2, "input": 3, "text": "private"},
    })
    assert panel.poll_terminal_diagnostics(request) == {
        "focus": {"insideTerminal": True},
        "inputEvents": {"keydown": 1, "beforeinput": 2, "input": 3},
    }
