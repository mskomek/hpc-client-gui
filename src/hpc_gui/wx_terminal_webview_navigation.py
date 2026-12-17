"""Native navigation events and document-generation ownership."""

from hpc_gui.wx_terminal_webview_support import _is_local_file_url
from hpc_gui.wx_terminal_webview_telemetry import TerminalWebViewTelemetryMixin

# A document navigation that never starts a new document (for example a
# WebKitGTK reload cancelled by a concurrent same-document fragment load)
# would otherwise leave the panel rejecting the surviving document forever.
NAVIGATION_RECOVERY_MS = 5000
MAX_NAVIGATION_RECOVERIES = 2


class TerminalNavigationMixin(TerminalWebViewTelemetryMixin):
    def _on_navigating(self, event):
        if not hasattr(self, "_navigation_pending"):
            self._init_webview_telemetry()
        try:
            url = event.GetURL() or ""
            if not _is_local_file_url(url):
                event.Veto()
                return
            fragment = url.partition("#")[2]
            document_url = url.partition("#")[0]
            base_url = getattr(self, "_gtk_base_url", "")
            fragment_command = fragment.startswith("hpc=") and document_url == base_url
            if not fragment_command:
                self._navigation_generation = getattr(self, "_navigation_generation", 0) + 1
                self._navigation_pending = True
                self._pending_document_id = None
                self._ready = False
                self._page_loaded = False
                self._record_webview_event("navigation-start", reason="document")
                self._arm_navigation_watchdog()
            else:
                self._record_webview_event("fragment-navigation", reason="bridge-command")
        except Exception:
            try:
                event.Veto()
                return
            except Exception:
                pass
        try:
            event.Skip()
        except Exception:
            pass

    def _arm_navigation_watchdog(self):
        # The initial load is owned by the readiness timer; only a
        # re-navigation away from a ready document needs recovery.
        if getattr(self, "_active_document_id", None) is None:
            return
        self._stop_navigation_watchdog()
        try:
            import wx

            if wx.GetApp() is None:
                return
            self._navigation_watchdog = wx.CallLater(
                NAVIGATION_RECOVERY_MS,
                self._on_navigation_watchdog,
                self._navigation_generation,
            )
        except Exception:
            self._navigation_watchdog = None

    def _stop_navigation_watchdog(self):
        watchdog = getattr(self, "_navigation_watchdog", None)
        self._navigation_watchdog = None
        if watchdog is not None:
            try:
                watchdog.Stop()
            except Exception:
                pass

    def _on_navigation_watchdog(self, generation):
        self._navigation_watchdog = None
        if (getattr(self, "_closed", False) or getattr(self, "_webview", None) is None
                or not getattr(self, "_navigation_pending", False)
                or generation != getattr(self, "_navigation_generation", None)):
            return
        attempts = getattr(self, "_navigation_recoveries", 0)
        if attempts >= MAX_NAVIGATION_RECOVERIES:
            self._record_webview_event("navigation-recovery-exhausted")
            return
        self._navigation_recoveries = attempts + 1
        self._record_webview_event("navigation-recovery", reason="document-not-started")
        try:
            self._webview.LoadURL(self._gtk_base_url)
        except Exception:
            pass

    def _on_new_window(self, event):
        try:
            event.Veto()
        except Exception:
            pass

    def _on_loaded(self, event):
        try:
            source = event.GetEventObject()
        except Exception:
            source = None
        current = getattr(self, "_webview", None)
        if getattr(self, "_closed", False) or (
            current is not None and source is not None and source is not current
        ):
            try:
                event.Skip()
            except Exception:
                pass
            return
        self._native_created = True
        self._page_loaded = True
        self._webview_failure_stage = "page-loaded"
        self._record_webview_event("page-loaded")
        self._update_accessibility_label()
        try:
            event.Skip()
        except Exception:
            pass
