"""SSH attachment and teardown behavior for the wx WebView terminal panel."""

from hpc_gui.core.i18n import t, unsubscribe_language_change
from hpc_gui.wx_terminal_webview_telemetry import record_webview_event


class TerminalLifecycleMixin:
    def _attach_ssh(self, ssh):
        self._ssh = ssh
        if ssh is None:
            self._update_status("disconnected")
            return
        # Resolve callbacks if not yet set
        if self._send_input is None:
            self._send_input = getattr(ssh, "send_shell_input", None)
        if self._resize_pty is None:
            self._resize_pty = getattr(ssh, "resize_shell_pty", None)
        # SSH ownership is independent of renderer generation. A WebView
        # retry must not orphan a still-current transport subscription.
        subs = getattr(ssh, "_wx_output_subscribers", None)
        if isinstance(subs, list):
            def subscriber(data):
                if self._closed or self._subscriber is not subscriber:
                    return
                try:
                    import wx as _wx
                    _wx.CallAfter(self._deliver_owned_output, subscriber, data)
                except Exception:
                    pass

            self._subscriber = subscriber
            self._subscribers_list = subs
            subs.append(subscriber)
        # Update header status
        self._update_status("connected")
        self._update_identity(ssh)

    def _deliver_owned_output(self, owner, data):
        if not self._closed and self._subscriber is owner:
            self.hpc_write(data)

    def _safe_deliver(self, gen, data):
        """Deliver output only if generation matches (stale output rejection)."""
        if self._closed or gen != self._generation:
            return
        self.hpc_write(data)

    def set_ssh(self, new_ssh):
        if self._closed:
            return
        if self._subscriber is not None and self._subscribers_list is not None:
            try:
                self._subscribers_list.remove(self._subscriber)
            except (ValueError, AttributeError):
                pass
        self._subscriber = None
        self._subscribers_list = None
        self._generation += 1
        # Queued output and paste belong to the previous connection.
        self._pending.clear()
        self._pending_bytes = 0
        self._pending_paste.clear()
        self._pending_paste_bytes = 0
        self._stop_fragment_ack_timer()
        self._stop_fragment_response_timer()
        self._gtk_queue.reset()
        self._gtk_screen_snapshot = None
        self._gtk_query_pending = False
        self._gtk_query_seq = None
        self._gtk_query_stale = False
        self._write_failure_shown = False
        self._ssh = new_ssh
        self._terminal_ssh = new_ssh
        self._send_input = getattr(new_ssh, "send_shell_input", None)
        self._resize_pty = getattr(new_ssh, "resize_shell_pty", None)
        compat = getattr(self, "_terminal_model", None)
        if compat is not None:
            compat._send_input = self._send_input
            compat._resize_pty = self._resize_pty
        if self._ready and self._is_parity:
            self._run_js(
                f"window.hpcSetSessionGeneration && window.hpcSetSessionGeneration({self._generation});"
            )
        if new_ssh is not None:
            self._attach_ssh(new_ssh)
            # The new PTY needs the current geometry even if the screen has
            # not changed since the old session's last fit notification.
            if self._last_resize is not None and callable(self._resize_pty):
                try:
                    self._resize_pty(*self._last_resize)
                except Exception as error:
                    self._last_resize_failed = self._last_resize
                    self._last_resize_error = type(error).__name__
                else:
                    self._last_resize_failed = None
                    self._last_resize_error = ""
        else:
            self._update_status("disconnected")
            self._update_identity(None)

    def close(self):
        """Release Python state without double-destroying parent-owned children.

        Keep the zero-argument callback contract for cleanup registries and
        compatibility subclasses. Destroy/EVT_WINDOW_DESTROY mark native
        parent ownership before calling this hook.
        """
        if self._closed:
            return
        parent_teardown = bool(getattr(self, "_native_parent_teardown", False))
        webview = self._webview
        record_webview_event(self, "panel-close", reason="parent-teardown" if parent_teardown else "close")
        if webview is not None:
            record_webview_event(self, "webview-destroy", controller_id=id(webview))
        self._closed = True
        self._ssh = self._terminal_ssh = None
        self._send_input = self._resize_pty = None
        compat = getattr(self, "_terminal_model", None)
        if compat is not None:
            compat._send_input = compat._resize_pty = None
        self._webview = None
        self._is_parity = False
        self._native_retry_scheduled = False
        # Drop retired controllers without touching them: still-attached
        # children are destroyed natively at panel teardown, and an explicit
        # Destroy here would repeat the in-flight-teardown race.
        try:
            self._retired_webviews = []
        except Exception:
            pass
        # Increment generation to cancel any in-flight callbacks
        self._generation += 1
        try:
            if self._readiness_timer and self._readiness_timer.IsRunning():
                self._readiness_timer.Stop()
        except Exception:
            pass
        try:
            if self._resize_timer and self._resize_timer.IsRunning():
                self._resize_timer.Stop()
        except Exception:
            pass
        # Retain the CallLater handle so shutdown can cancel retries that
        # would otherwise keep a destroyed native panel alive until firing.
        retry = getattr(self, "_native_retry_timer", None)
        self._native_retry_timer = None
        if retry is not None:
            try:
                retry.Stop()
            except Exception:
                pass
        watchdog = getattr(self, "_navigation_watchdog", None)
        self._navigation_watchdog = None
        if watchdog is not None:
            try:
                watchdog.Stop()
            except Exception:
                pass
        self._stop_fragment_ack_timer()
        self._stop_fragment_response_timer()
        self._gtk_queue.reset()
        self._gtk_screen_snapshot = None
        self._gtk_query_pending = False
        self._gtk_query_seq = None
        self._gtk_query_stale = False
        self._gtk_send_scheduled = False
        # Unsubscribe
        if self._subscriber is not None and self._subscribers_list is not None:
            try:
                self._subscribers_list.remove(self._subscriber)
            except Exception:
                pass
            self._subscriber = None
            self._subscribers_list = None
        # Clear pending
        self._pending.clear()
        self._pending_bytes = 0
        self._pending_paste.clear()
        self._pending_paste_bytes = 0
        self._write_failure_shown = False
        try:
            unsubscribe_language_change(self._lang_cb)
        except Exception:
            pass
        # The owning wx panel controls the native lifetime of its WebView
        # children. close() also runs as a cleanup callback while the frame is
        # still alive, so destroying the child here can race queued WebView2
        # creation events or a later parent-driven teardown. Only detach our
        # Python reference; wx will destroy the child once with its parent.
        #
        # Stop() is useful for an initialized, still-live view, but it is not
        # safe during a native destroy event or while a WebView2 controller is
        # still being created asynchronously.
        being_deleted = False
        try:
            is_being_deleted = getattr(self, "IsBeingDeleted", None)
            if callable(is_being_deleted):
                being_deleted = bool(is_being_deleted())
        except Exception:
            being_deleted = False
        native_create_pending = (
            not getattr(self, "_native_created", False)
            and (
                getattr(self, "_webview_pending_native", False)
                or getattr(self, "_webview_legacy_edge", False)
            )
        )
        if (
            webview is not None
            and not parent_teardown
            and not being_deleted
            and not native_create_pending
        ):
            try:
                webview.Stop()
            except Exception:
                pass

    def _update_status(self, state: str):
        """Update the connection status label. States: disconnected, connecting, connected, reconnecting."""
        label_map = {
            "disconnected": t("login.status_disconnected"),
            "connecting": t("login.status_connecting"),
            "connected": t("login.status_connected"),
            "reconnecting": t("login.status_reconnecting"),
        }
        self._status_text = label_map.get(state, state)
        try:
            self._status_label.SetLabel(self._status_text)
        except Exception:
            pass

    def _update_identity(self, ssh):
        """Update the identity label with user@host from SSH, if available."""
        identity = ""
        try:
            info = getattr(ssh, "info", None)  # SSHClientWrapper keeps SSHConnInfo here
            user = getattr(ssh, "_username", None) or getattr(ssh, "username", None) or getattr(info, "username", None)
            host = (getattr(ssh, "_hostname", None) or getattr(ssh, "hostname", None)
                    or getattr(ssh, "_host", None) or getattr(info, "host", None))
            if user and host:
                identity = f"{user}@{host}"
        except Exception:
            pass
        self._identity_text = identity
        try:
            self._identity_label.SetLabel(identity)
        except Exception:
            pass

    def _on_destroy(self, event):
        # wx.WindowDestroyEvent is a CommandEvent: child destruction can
        # propagate to this panel. Retired WebView2 controls are deliberately
        # destroyed after replacement reaches ready; their destroy events must
        # NEVER close the still-live terminal panel.
        try:
            destroyed = event.GetWindow()
        except (AttributeError, RuntimeError):
            try:
                destroyed = event.GetEventObject()
            except (AttributeError, RuntimeError):
                destroyed = None
        try:
            if destroyed is self or (destroyed is not None and destroyed == self):
                self._native_parent_teardown = True
                self.close()
        except RuntimeError:
            pass
        try:
            event.Skip()
        except Exception:
            pass

    # ---------- Compat seam for old wx_terminal tests ----------

    # Note: _wx_terminal_is_webview and _wx_terminal_is_parity are plain
    # attributes set in _build_ui (not properties) to avoid setter conflicts.
    # _ready is the readiness flag; expose via _wx_terminal_ready for tests via
    # regular attribute.

    # For lifecycle
    def Destroy(self):  # type: ignore[override]
        self._native_parent_teardown = True
        self.close()
        try:
            return super().Destroy()  # type: ignore
        except Exception:
            return False

    @property
    def _wx_terminal_ready(self):
        return getattr(self, "_ready", False)
