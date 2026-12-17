"""WebView event bridge and readiness recovery for the wx terminal panel."""

import json

from hpc_gui.core.i18n import t
from hpc_gui.wx_terminal_webview_navigation import TerminalNavigationMixin


class TerminalBridgeMixin(TerminalNavigationMixin):
    def _on_native_created(self, event):
        """Defer loading until WebView2 has completed native initialization.

        A stale CREATED event from a retired controller must never navigate
        the replacement. CallAfter also protects synchronous creation paths.
        """
        try:
            controller = event.GetEventObject()
        except Exception:
            controller = None
        try:
            current = getattr(self, "_webview", None)
            if not self._closed and (controller is None or controller is current):
                import wx
                wx.CallAfter(self._navigate_after_creation, controller)
        finally:
            try:
                event.Skip()
            except Exception:
                pass

    def _navigate_after_creation(self, controller):
        if (self._closed or self._webview is None
                or (controller is not None and controller != self._webview)):
            return
        self._native_created = True
        self._load_terminal_page()

    def _update_accessibility_label(self) -> None:
        webview = getattr(self, "_webview", None)
        if webview is None:
            return
        label = t("login.terminal_accessible_name")
        try:
            webview.SetName(label)
            webview.SetAccessibleName(label)
        except Exception:
            pass
        if not getattr(self, "_page_loaded", True):
            return
        script = (
            "window.hpcSetAccessibilityLabel && "
            f"window.hpcSetAccessibilityLabel({json.dumps(label, ensure_ascii=False)});"
        )

        def update_dom_label() -> None:
            if getattr(self, "_closed", False) or getattr(self, "_webview", webview) is not webview:
                return
            try:
                # Linux uses the strict-CSP local fragment transport; a
                # direct RunScript eval is disallowed by the terminal page.
                self._run_js(script)
            except Exception:
                pass

        try:
            import wx

            if wx.GetApp() is not None and isinstance(webview, wx.Window):
                wx.CallAfter(update_dom_label)
                return
        except Exception:
            pass
        update_dom_label()

    def _on_error(self, event):
        if getattr(self, "_closed", False):
            try:
                event.Skip()
            except Exception:
                pass
            return
        # wxWidgets emits ERROR after its native WebView2 create callback
        # completes with E_ABORT. Do not mistake it for a page load failure:
        # only now is the failed controller safe to retire before retrying.
        try:
            controller = event.GetEventObject()
        except Exception:
            controller = None
        if controller is not None and controller is not self._webview:
            try:
                event.Skip()
            except Exception:
                pass
            return
        try:
            detail = event.GetString() if hasattr(event, "GetString") else ""
        except Exception:
            detail = ""
        self._record_webview_event(
            "webview-error", reason="native-create" if not self._native_created else "navigation"
        )
        aborted = "operation aborted" in detail.casefold() or "0x80004004" in detail.lower()
        native_failed = (
            not getattr(self, "_native_created", False)
            and (
                getattr(self, "_webview_pending_native", False)
                or (getattr(self, "_webview_legacy_edge", False) and aborted)
            )
        )
        try:
            self._webview_failure_stage = (
                "native-create-error" if native_failed else "navigation-error"
            )
            self._webview_failure_detail = detail
            self._diagnostic_text = self._build_diagnostic_text(f"WebView error: {detail}")
        except Exception:
            pass
        try:
            self._status_label.SetLabel(t("login.terminal_page_failed"))
        except Exception:
            pass
        if (native_failed and not self._closed and not self._ready
                and not getattr(self, "_native_retry_scheduled", False)
                and self._webview_create_attempts < self._webview_max_attempts):
            self._native_retry_scheduled = True
            self._native_create_errors = getattr(self, "_native_create_errors", 0) + 1
            try:
                if self._readiness_timer and self._readiness_timer.IsRunning():
                    self._readiness_timer.Stop()
            except Exception:
                pass
            import wx
            self._native_retry_timer = wx.CallLater(
                300, self._retry_webview_creation, True
            )
        try:
            event.Skip()
        except Exception:
            pass

    def _on_script_message(self, event):
        if self._closed:
            return
        if not hasattr(self, "_navigation_pending"):
            self._init_webview_telemetry()
        try:
            source = event.GetEventObject() if hasattr(event, "GetEventObject") else None
            if source is not None and source is not self._webview:
                return
            raw = ""
            # wx API varies: GetString / GetMessage / GetValue
            if hasattr(event, "GetString"):
                raw = event.GetString()
            elif hasattr(event, "GetMessage"):
                raw = event.GetMessage()
            else:
                raw = str(event)
            # Some backends wrap JSON in extra quoting; handle both
            msg = None
            try:
                msg = json.loads(raw)
                # If the payload was double-encoded (string containing JSON), decode again
                if isinstance(msg, str):
                    try:
                        msg = json.loads(msg)
                    except Exception:
                        pass
            except Exception:
                # Try to extract JSON substring
                try:
                    # Find first { and last }
                    s = raw.strip()
                    if s.startswith('"') and s.endswith('"'):
                        s = json.loads(s)
                    msg = json.loads(s)
                except Exception:
                    return
            if not isinstance(msg, dict):
                return
            mtype = msg.get("type")
            document_id = msg.get("documentId")
            if mtype == "document-start":
                if (not isinstance(document_id, str) or len(document_id) != 32
                        or any(char not in "0123456789abcdef" for char in document_id)):
                    self._record_webview_event("document-start-rejected", message_type=mtype)
                    return
                if document_id == getattr(self, "_active_document_id", None):
                    self._record_webview_event("stale-document-start-rejected", document_id=document_id)
                    return
                if not getattr(self, "_navigation_pending", False):
                    self._navigation_generation += 1
                    self._ready = False
                    self._page_loaded = False
                    self._record_webview_event("navigation-inferred", reason="new-document")
                self._pending_document_id = document_id
                self._navigation_pending = False
                self._record_webview_event("document-start", document_id=document_id)
                return
            if (not isinstance(document_id, str) or len(document_id) != 32
                    or any(char not in "0123456789abcdef" for char in document_id)):
                self._record_webview_event("document-identity-rejected", message_type=mtype)
                return
            if getattr(self, "_navigation_pending", False):
                self._record_webview_event(
                    "stale-message-rejected", document_id=document_id, message_type=mtype
                )
                return
            expected_document_id = (getattr(self, "_pending_document_id", None)
                                    or getattr(self, "_active_document_id", None))
            if document_id != expected_document_id:
                self._record_webview_event(
                    "stale-message-rejected", document_id=document_id, message_type=mtype
                )
                return
            if mtype in {"xterm-opened", "fit-ready"}:
                self._record_webview_event(mtype, document_id=document_id)
                return
            if mtype == "terminal-diagnostics":
                self._accept_terminal_diagnostics(msg)
                return
            if mtype == "native-screen-response":
                self._record_webview_event(
                    "snapshot-response", document_id=document_id, message_type=mtype
                )
                self._accept_native_snapshot(msg)
                return
            if mtype == "bridge-ack":
                self._fragment_acknowledged(msg.get("seq"))
                return
            if mtype == "bridge-response":
                if msg.get("op") == "hpcGetScreenState":
                    self._record_webview_event(
                        "snapshot-response", document_id=document_id, message_type=mtype
                    )
                if (self._gtk_query_pending
                        and type(msg.get("seq")) is int
                        and msg.get("seq") == self._gtk_query_seq
                        and msg.get("generation") == self._generation):
                    value = msg.get("value")
                    stale = getattr(self, "_gtk_query_stale", False)
                    self._gtk_screen_snapshot = (
                        value if isinstance(value, dict) and not stale else None
                    )
                    if self._gtk_screen_snapshot is not None:
                        self._record_webview_event(
                            "snapshot-response-accepted", request=msg.get("seq"),
                            transport="gtk-fragment",
                        )
                    self._stop_fragment_response_timer()
                    self._gtk_query_pending = False
                    self._gtk_query_seq = None
                    self._gtk_query_stale = False
                return
            if mtype == "ready":
                if document_id != getattr(self, "_pending_document_id", None):
                    self._record_webview_event(
                        "ready-rejected", document_id=document_id, message_type=mtype
                    )
                    return
                self._active_document_id = document_id
                self._pending_document_id = None
                self._record_webview_event(
                    "ready-acknowledged", document_id=document_id, message_type=mtype
                )
                self._on_bridge_ready()
            elif mtype == "input":
                generation = msg.get("sessionGeneration")
                if type(generation) is not int or generation != self._generation:
                    return
                generation = msg.get("pasteGeneration")
                if generation is not None and (type(generation) is not int or generation != self._generation):
                    return
                data = msg.get("data") or ""
                # Single bridge must not log terminal input — do not log data
                self._handle_input(data)
            elif mtype == "resize":
                generation = msg.get("sessionGeneration")
                if type(generation) is not int or generation != self._generation:
                    return
                cols = int(msg.get("cols") or 0)
                rows = int(msg.get("rows") or 0)
                pw = int(msg.get("pixelWidth") or 0)
                ph = int(msg.get("pixelHeight") or 0)
                self._handle_resize(cols, rows, pw, ph)
        except Exception:
            pass

    def _on_bridge_ready(self):
        if self._closed:
            return
        first_ready = not self._ready
        self._webview_failure_stage = "ready"
        self._ready = True
        self._navigation_recoveries = 0
        self._stop_navigation_watchdog()
        self._record_webview_event("bridge-ready")
        self._run_js(
            f"window.hpcSetSessionGeneration && window.hpcSetSessionGeneration({self._generation});"
        )
        if first_ready:
            # A replacement made it: retired controllers have been silent
            # since their readiness timeout, so they are safe to destroy.
            retired, self._retired_webviews = self._retired_webviews, []
            for dead in retired:
                try:
                    dead.Destroy()
                except Exception:
                    pass
            try:
                if self._readiness_timer and self._readiness_timer.IsRunning():
                    self._readiness_timer.Stop()
            except Exception:
                pass
            self._flush_pending()
            self._flush_pending_paste()
        if getattr(self, "_gtk_fragment_transport", False):
            # Resend a command held while the replacement document loaded;
            # window.name sequence tracking keeps it at-most-once.
            self._send_next_fragment()
        # Every loaded document gets its session owner and initial fit. A
        # renderer reload resets the JavaScript generation to null even when
        # the native panel remains ready.
        self._schedule_fit()
        try:
            if self.IsShownOnScreen():
                self.hpc_focus()
        except Exception:
            pass

    def _on_readiness_timeout(self, _evt=None):
        if self._closed or self._ready:
            return
        self._webview_failure_stage = "bridge-timeout"
        self._record_webview_event("readiness-timeout", stage=self._webview_failure_stage)
        # Readiness timeout — show diagnostic but remain functional if ready arrives later
        try:
            self._status_label.SetLabel(t("login.terminal_readiness_timeout"))
        except Exception:
            pass
        # REL-046: a native controller that aborted silently (e.g. WebView2
        # E_ABORT 0x80004004 on cold start) never fires loaded/ready/error, so
        # polling alone cannot recover it. Bounded recreate while attempts
        # remain; the last attempt keeps the diagnostic state above.
        # Do not clear pending — if ready arrives late, flush then
        try:
            being_deleted = False
            is_being_deleted = getattr(self, "IsBeingDeleted", None)
            if callable(is_being_deleted):
                being_deleted = bool(is_being_deleted())
        except Exception:
            being_deleted = False
        if (((getattr(self, "_webview_pending_native", False)
                 or getattr(self, "_webview_legacy_edge", False))
                and not getattr(self, "_native_created", False))
                or getattr(self, "_native_retry_scheduled", False)):
            # Unknown completion state: never start overlapping WebView2
            # controllers while the previous native create is still in flight.
            return
        if (not being_deleted and self._webview is not None
                and self._webview_create_attempts < self._webview_max_attempts):
            self._retry_webview_creation()

    def _retry_webview_creation(self, native_completed=False) -> None:
        """Detach a never-ready native controller and mount a fresh one.

        Bounded by _webview_max_attempts, never runs after close(), never
        touches a panel under destruction, never duplicates the mount (the
        old controller is detached from the sizer first). The old controller
        is NOT destroyed here: destroying a controller whose async native
        creation may still be in flight caused a native fastfail (0xC0000409).
        It is retired and destroyed only after the replacement reaches
        bridge-ready (see _on_bridge_ready); if no replacement ever readies,
        panel teardown destroys it natively. Stale callbacks are impossible:
        the old control leaves the layout before the new one exists and the
        generation is bumped.
        """
        self._native_retry_scheduled = False
        self._native_retry_timer = None
        try:
            if self._closed or self._ready:
                return
            is_being_deleted = getattr(self, "IsBeingDeleted", None)
            if callable(is_being_deleted) and bool(is_being_deleted()):
                return
            # Invalidate anything in flight from the aborted controller.
            self._generation += 1
            self._page_loaded = False
            old = self._webview
            self._record_webview_event("webview-retired", reason=self._webview_failure_stage)
            self._webview = None
            for timer_attr in ("_readiness_timer", "_resize_timer"):
                try:
                    timer = getattr(self, timer_attr, None)
                    if timer is not None:
                        try:
                            if timer.IsRunning():
                                timer.Stop()
                        except Exception:
                            pass
                        try:
                            timer.Destroy()
                        except Exception:
                            pass
                except Exception:
                    pass
                try:
                    setattr(self, timer_attr, None)
                except Exception:
                    pass
            sizer = None
            try:
                sizer = self.GetSizer()
            except Exception:
                sizer = None
            if old is not None:
                try:
                    if sizer is not None:
                        sizer.Detach(old)
                except Exception:
                    pass
                if native_completed:
                    # The native ERROR event was queued after the controller's
                    # completion callback, so its destroy no longer races
                    # CreateCoreWebView2Controller.
                    try:
                        old.Destroy()
                    except Exception:
                        pass
                else:
                    # Never destroy a controller that might still be creating.
                    self._retired_webviews.append(old)
            self._webview_failure_detail = (
                f"recreate attempt {self._webview_create_attempts + 1}"
                f"/{self._webview_max_attempts} after stage={self._webview_failure_stage}"
            )
            if sizer is None:
                return
            # A failed WebView2 controller can poison the cached native
            # environment. Retry with a fresh configuration, not the same one.
            from hpc_gui.wx_terminal_webview_factory import invalidate_failed_edge_configuration
            invalidate_failed_edge_configuration()
            self._mount_webview(sizer)
            try:
                self.Layout()
            except Exception:
                pass
        except Exception:
            pass

    # ---------- Input / Resize ----------

