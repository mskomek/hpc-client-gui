"""Semantic transfer status rendering and idempotent cleanup."""
from hpc_gui._wx_transfer_common import (
    clear_pending_progress, find_row, priority_label, progress_text, reset_progress,
)
from hpc_gui.core.i18n import t, unsubscribe_language_change


def set_status(state, widget, key, **params):
    state["status_message"] = (key, params)
    widget.SetLabel(t(key).format(**params))


def set_progress_status(state, widget, item, done, total, *, now=None):
    from time import monotonic

    observed = monotonic() if now is None else now
    sample = (item, done, total, observed)
    state["status_message"] = ("progress", sample)
    label = progress_text(state, item, done, total, now=observed)
    widget.SetLabel(label)
    return label


def refresh_status(state, widget):
    key, params = state.get("status_message", ("transfer.no_active_transfer", {}))
    if key == "progress":
        item, done, total, observed = params
        widget.SetLabel(progress_text(state, item, done, total, now=observed))
    else:
        widget.SetLabel(t(key).format(**params))


def refresh_rows(state, controls):
    active = state.get("active_rows", set())
    for name, key in (("queue", "transfer.queue_tab"), ("failed", "transfer.failed_tab"),
                      ("completed", "transfer.completed_tab")):
        listing = controls[name]
        for iid, item in state.get(name + "_map", {}).items():
            row = find_row(state, listing, iid)
            if row < 0:
                continue
            label = t(key)
            if name == "queue" and iid in active:
                label = t("transfer.active_item").format(item=item.label())
            elif name == "failed":
                error = str(getattr(item, "error_message", "") or "").strip()
                if error:
                    label += ": " + error
            listing.SetItem(row, 5, priority_label(item))
            listing.SetItem(row, 6, label)


def cleanup_transfer(state, listener):
    """Cleanup once on explicit close or native parent destruction."""
    if state.get("closed"):
        return False
    state["closed"] = True
    unsubscribe_language_change(listener)
    clear_pending_progress(state)
    reset_progress(state)
    state.pop("status_message", None)
    state.pop("active_rows", None)
    ctrl = state.get("controller")
    try:
        engine = getattr(ctrl, "engine", None)
        if engine is not None and not engine.wait(0):
            for owner in (ctrl, engine):
                cancel = getattr(owner, "cancel_all", None) or getattr(owner, "cancel", None)
                if callable(cancel):
                    cancel()
                    break
    except Exception:
        pass
    return True
