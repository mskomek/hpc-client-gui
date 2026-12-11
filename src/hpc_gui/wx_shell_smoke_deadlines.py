"""Deadline transitions for packaged wx terminal smoke phases."""

TERMINAL_PHASE_TIMEOUT_SECONDS = 12


def begin_terminal_smoke_phase(state, phase, *, now):
    """Start a terminal phase with a fresh bounded wait deadline."""
    state["phase"] = phase
    state["deadline"] = now + TERMINAL_PHASE_TIMEOUT_SECONDS
