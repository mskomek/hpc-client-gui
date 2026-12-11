"""Detached transfer progress callbacks (branch-internal leaf)."""

from __future__ import annotations

from typing import Any

from hpc_gui._wx_transfer_common import (
    gauge_range_value, is_safe, reset_progress, update_button_state,
)
from hpc_gui._wx_transfer_status import cleanup_transfer, refresh_status, set_progress_status, set_status
from hpc_gui.core.i18n import t


def bind_detached(host, state: dict[str, Any], controls: dict[str, Any]):
    """Create detached callbacks closing over explicit host/state/controls."""
    try:
        import wx
    except ImportError:
        wx = None  # type: ignore[assignment]

    def update_queue(event, item):
        if not is_safe(host, state, controls.get("detail")):
            return
        try:
            if event in {"started", "completed", "failed", "removed"}:
                reset_progress(state, item)
            if event == "started":
                set_status(state, controls["detail"], "transfer.active_item", item=item.label())
            elif event == "completed":
                set_status(state, controls["detail"], "transfer.completed_tab")
            elif event == "failed":
                set_status(state, controls["detail"], "transfer.errors_tab")
            update_button_state(host, state, controls, False)
        except RuntimeError:
            return

    def update_progress(item, done, total, *, now=None):
        if not is_safe(host, state, controls.get("detail")):
            return
        try:
            maximum, value = gauge_range_value(done, total)
            controls["gauge"].SetRange(maximum)
            controls["gauge"].SetValue(value)
            set_progress_status(state, controls["detail"], item, done, total, now=now)
        except RuntimeError:
            return

    def finish():
        if not is_safe(host, state, controls.get("detail")):
            return
        try:
            controller_value = state.get("controller")
            if controller_value and controller_value.engine.failed:
                last = controller_value.engine.failed[-1][1] if controller_value.engine.failed else ""
                if last == "cancelled":
                    set_status(state, controls["detail"], "transfer.cancelled")
                else:
                    set_status(state, controls["detail"], "transfer.errors_tab")
            elif controller_value:
                set_status(state, controls["detail"], "transfer.completed_tab")
            controls["cancel"].Disable()
        except RuntimeError:
            return

    def finish_error(message):
        if not is_safe(host, state, controls.get("detail")):
            return
        try:
            set_status(state, controls["detail"], "transfer.errors_tab")
            controls["cancel"].Disable()
        except RuntimeError:
            return

    def cancel_transfer(_event):
        value = state.get("controller")
        if value:
            m = getattr(value, "cancel_all", None) or getattr(value, "cancel", None)
            if callable(m):
                m()
            else:
                eng = getattr(value, "engine", None)
                if eng:
                    m2 = getattr(eng, "cancel_all", None) or getattr(eng, "cancel", None)
                    if callable(m2):
                        m2()
            if is_safe(host, state, controls.get("detail")):
                try:
                    set_status(state, controls["detail"], "transfer.cancelled")
                    controls["cancel"].Disable()
                except RuntimeError:
                    pass

    def close(_event=None):
        if cleanup_transfer(state, refresh_labels):
            try:
                host.Hide()
                host.Destroy()
            except RuntimeError:
                pass
        if _event is not None:
            _event.Skip()

    def refresh_labels(_language=None):
        if state.get("closed"):
            return
        try:
            host.set_host_title(t("transfer.ftp_activity_title"))
            controls["title"].SetLabel(t("transfer.ftp_activity_title"))
            controls["cancel"].SetLabel(t("transfer.cancel"))
            refresh_status(state, controls["detail"])
            update_button_state(host, state, controls, False)
            host.Layout()
        except RuntimeError:
            return

    if wx is not None:
        controls["cancel"].Bind(wx.EVT_BUTTON, cancel_transfer)

    return {
        "update_queue": update_queue,
        "update_progress": update_progress,
        "finish": finish,
        "finish_error": finish_error,
        "cancel_transfer": cancel_transfer,
        "close": close,
        "refresh_labels": refresh_labels,
    }


__all__ = ["bind_detached"]
