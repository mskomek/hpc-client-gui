"""Final transfer/readback/reconnect phase of the packaged wx smoke."""

from __future__ import annotations

import time

from hpc_gui.wx_shell_smoke_reconnect import reconnect_packaged_smoke_session


RECONNECT_FRESH_MARKER = "PACKAGED-RECONNECT-FRESH"
RECONNECT_STALE_MARKER = "PACKAGED-STALE-OUTPUT-MUST-DROP"


def send_reconnect_probe(state, command, timeout, finish, clock=time.monotonic):
    """Send the fresh-session readback probe once and start its deadline."""
    smoke_session = state.get("smoke_session")
    ssh = smoke_session.get("ssh") if isinstance(smoke_session, dict) else None
    send_text = getattr(ssh, "send_shell_text", None)
    if not callable(send_text):
        finish("reconnect_fresh_identity:command_sender_unavailable")
        return False
    try:
        sent = send_text(command + "\n")
    except Exception:
        sent = False
    if not sent:
        finish("reconnect_fresh_identity:command_send_failed")
        return False
    state["phase"] = 6
    state["deadline"] = clock() + timeout
    return True


def verify_reconnect_readback(buffer, fresh, stale):
    """Missing fresh renderer evidence is pending, never a PASS."""
    if not isinstance(buffer, str):
        return None
    if stale in buffer:
        return False
    return True if fresh in buffer else None


def finish_terminal_acceptance_phase(
    state, checks, session_state, frame, lifecycle, panel, retry, finish, send_command
):
    transfer_panel = session_state.get("embedded_transfers_panel")
    controls = getattr(transfer_panel, "_wx_transfer_controls", {})
    queue = controls.get("queue") if transfer_panel else None
    item = state.get("transfer_item")
    state["queue_count"] = queue.GetItemCount() if queue is not None else None
    state["queue_text"] = (
        queue.GetItemText(0) if queue is not None and queue.GetItemCount() else None
    )
    if queue is None or queue.GetItemCount() < 1 or queue.GetItemText(0) != item.src:
        retry()
        return
    checks["transfer_queue_render"] = "PASS"
    checks["terminal_readback"] = "PASS"
    try:
        evidence = reconnect_packaged_smoke_session(
            session_state, frame, lifecycle, panel, state["smoke_session"]
        )
        state["smoke_session"] = evidence["session"]
        state["reconnect_evidence"] = {
            key: value for key, value in evidence.items() if key != "session"
        }
        if not all(value is True for key, value in evidence.items() if key != "session"):
            finish("reconnect_fresh_identity:state_mismatch")
            return
        # Observe a new keyboard/SSH round-trip before accepting reconnect.
        if not send_command("echo " + RECONNECT_FRESH_MARKER, 6):
            return
        retry()
    except Exception as exc:
        finish(f"reconnect_fresh_identity:{type(exc).__name__}")
        return
