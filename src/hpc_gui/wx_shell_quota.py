"""Connection-owned quota query and GUI delivery, without cross-session reuse."""
from __future__ import annotations

from hpc_gui.core.i18n import t
from hpc_gui.services.quota_contracts import QuotaResult
from hpc_gui.services.quota_monitor import QuotaMonitor, build_production_quota_backend_registry
from hpc_gui.services.session_quota import resolve_session_quota


def clear_shell_quota(state):
    owner = state.pop("_quota_owner", None)
    state.pop("_quota_status", None)
    if owner is not None:
        owner["monitor"].close()


def start_shell_quota(state, session, lifecycle, dispatch, refresh_status):
    clear_shell_quota(state)
    if lifecycle is None or getattr(lifecycle, "shutdown_started", False) or not isinstance(session, dict):
        return
    ssh = session.get("ssh")
    # Derive the subject from the authenticated transport, not a saved guess.
    user = ""
    try:
        transport = getattr(getattr(ssh, "client", None), "get_transport", lambda: None)()
        if transport is not None and transport.is_authenticated() and transport.is_active():
            username = transport.get_username()
            user = username if isinstance(username, str) else ""
    except (AttributeError, TypeError, OSError, RuntimeError):
        pass
    request = resolve_session_quota(session.get("profile"), user)
    if request.state == "not_configured":
        return
    state["_quota_status"] = (request.state, None)
    run = getattr(ssh, "run_quota", None)
    if request.state != "eligible" or not callable(run):
        if request.state == "eligible":
            state["_quota_status"] = ("incomplete/unsupported", None)
        return
    if not state.get("_quota_cleanup_registered"):
        lifecycle.register_cleanup(lambda: clear_shell_quota(state))
        state["_quota_cleanup_registered"] = True
    monitor = QuotaMonitor(build_production_quota_backend_registry(), run)
    owner = {"monitor": monitor}
    state["_quota_owner"] = owner
    generation = state.get("generation")
    state["_quota_status"] = ("loading", None)

    def current():
        return (not getattr(lifecycle, "shutdown_started", False)
                and state.get("session") is session
                and state.get("generation") == generation
                and state.get("_quota_owner") is owner)

    def finish(result):
        if not current():
            return
        state["_quota_status"] = (result.state, result)
        clear_owner()
        refresh_status()

    def clear_owner():
        if state.get("_quota_owner") is owner:
            state.pop("_quota_owner", None)
        monitor.close()

    def complete(future):
        if not current():
            return
        try:
            result = future.result()
        except Exception:
            result = QuotaResult("error")
        dispatch(lambda: finish(result))

    try:
        future = monitor.refresh(request.source, connection_id=str(generation),
                                 provider_id=request.provider_id, subject=request.subject)
        if future is None:
            state["_quota_status"] = ("incomplete/unsupported", None)
            clear_owner()
        else:
            future.add_done_callback(complete)
    except Exception:
        state["_quota_status"] = ("error", None)
        clear_owner()


def shell_quota_label(state):
    status, result = state.get("_quota_status", ("not_configured", None))
    keys = {
        "disabled": "connection.quota_status_off",
        "ready_not_enabled": "connection.quota_status_backend_required",
        "incomplete/unsupported": "connection.quota_runtime_unsupported",
        "invalid_configuration": "connection.quota_status_invalid",
        "loading": "connection.quota_runtime_loading",
        "error": "connection.quota_runtime_error",
        "stale": "connection.quota_runtime_error",
    }
    if status == "ok" and result is not None:
        # Only display reported quantities; never invent a missing limit.
        used, limit = result.used_bytes, result.soft_limit_bytes
        if used is None:
            return t("connection.quota_runtime_error")
        amount = f"{used:,}" if limit is None else f"{used:,} / {limit:,}"
        return t("connection.quota_runtime_report").format(storage=result.storage_id or "-", amount=amount)
    return t(keys[status]) if status in keys else ""
