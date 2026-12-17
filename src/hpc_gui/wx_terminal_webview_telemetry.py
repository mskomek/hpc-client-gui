"""Bounded, content-free lifecycle evidence for native terminal WebViews."""

from time import monotonic_ns


class TerminalWebViewTelemetryMixin:
    """Record ordering without retaining terminal contents or URLs."""

    _TELEMETRY_LIMIT = 256
    _TELEMETRY_FIELDS = frozenset({
        "document_id", "handler", "message_type", "reason", "registered",
        "request", "transport", "controller_id", "stage",
    })

    def _init_webview_telemetry(self) -> None:
        self._webview_telemetry = []
        self._webview_telemetry_sequence = 0
        self._navigation_generation = 0
        self._active_document_id = None
        self._pending_document_id = None
        self._navigation_pending = False

    def _record_webview_event(self, name: str, **fields) -> None:
        events = getattr(self, "_webview_telemetry", None)
        if events is None:
            self._init_webview_telemetry()
            events = self._webview_telemetry
        self._webview_telemetry_sequence += 1
        event = {
            "sequence": self._webview_telemetry_sequence,
            "elapsed_ns": monotonic_ns(),
            "navigation_generation": self._navigation_generation,
            "event": str(name),
        }
        event.update({key: value for key, value in fields.items()
                      if key in self._TELEMETRY_FIELDS})
        events.append(event)
        if len(events) > self._TELEMETRY_LIMIT:
            del events[:len(events) - self._TELEMETRY_LIMIT]

    def webview_lifecycle_telemetry(self) -> tuple[dict, ...]:
        """Return a defensive snapshot suitable for failure diagnostics."""
        return tuple(dict(item) for item in getattr(self, "_webview_telemetry", ()))


def record_webview_event(target, name: str, **fields) -> None:
    recorder = getattr(target, "_record_webview_event", None)
    if callable(recorder):
        recorder(name, **fields)
