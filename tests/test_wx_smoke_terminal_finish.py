"""Reconnect readback must use the fresh shell and only enter wait after send."""

from types import SimpleNamespace

from hpc_gui.wx_shell_smoke_terminal_finish import send_reconnect_probe


def test_reconnect_probe_sends_one_line_and_starts_deadline_after_success():
    sent = []
    failures = []
    state = {"phase": 4, "deadline": 10, "smoke_session": {}}
    state["smoke_session"]["ssh"] = SimpleNamespace(
        send_shell_text=lambda text: sent.append(text) or True
    )

    result = send_reconnect_probe(
        state, "echo fresh", 6, failures.append, clock=lambda: 20
    )

    assert result is True
    assert sent == ["echo fresh\n"]
    assert state["phase"] == 6
    assert state["deadline"] == 26
    assert failures == []


def test_reconnect_probe_failure_finishes_without_entering_readback_phase():
    failures = []
    state = {
        "phase": 4,
        "deadline": 10,
        "smoke_session": {"ssh": SimpleNamespace(send_shell_text=lambda _text: False)},
    }

    result = send_reconnect_probe(
        state, "echo fresh", 6, failures.append, clock=lambda: 20
    )

    assert result is False
    assert state["phase"] == 4
    assert state["deadline"] == 10
    assert failures == ["reconnect_fresh_identity:command_send_failed"]


def test_reconnect_probe_rejects_missing_sender():
    failures = []
    state = {"phase": 4, "smoke_session": {}}

    assert send_reconnect_probe(state, "echo fresh", 6, failures.append) is False
    assert state["phase"] == 4
    assert failures == ["reconnect_fresh_identity:command_sender_unavailable"]
