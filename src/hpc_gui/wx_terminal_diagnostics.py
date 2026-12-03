"""Bounded asynchronous terminal diagnostics; never store keystroke content."""


class TerminalDiagnosticsMixin:
    def request_terminal_diagnostics(self):
        if self._closed or not self._ready or not self._is_parity or self._webview is None:
            return None
        request = getattr(self, "_diagnostic_seq", 0) + 1
        self._diagnostic_seq = request
        self._diagnostic_owner = (self._generation, request)
        self._diagnostic_result = None
        if self._run_js(f"window.hpcRequestDiagnostics && window.hpcRequestDiagnostics({request});") is False:
            self._diagnostic_owner = None
            return None
        return request

    def poll_terminal_diagnostics(self, request):
        if self._closed or request is None:
            return None
        if getattr(self, "_diagnostic_owner", None) != (self._generation, request):
            return None
        return self._diagnostic_result

    def _accept_terminal_diagnostics(self, message):
        request = message.get("request")
        if self._closed or type(request) is not int:
            return
        if getattr(self, "_diagnostic_owner", None) != (self._generation, request):
            return
        focus, events = message.get("focus"), message.get("inputEvents")
        keys = ("keydown", "beforeinput", "input")
        if not isinstance(focus, dict) or type(focus.get("insideTerminal")) is not bool:
            return
        if not isinstance(events, dict) or any(
            type(events.get(key)) is not int or not 0 <= events[key] <= 9007199254740991
            for key in keys
        ):
            return
        self._diagnostic_result = {
            "focus": {"insideTerminal": focus["insideTerminal"]},
            "inputEvents": {key: events[key] for key in keys},
        }
