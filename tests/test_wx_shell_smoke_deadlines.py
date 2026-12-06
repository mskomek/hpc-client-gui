import pytest

from hpc_gui.wx_shell_smoke_deadlines import begin_terminal_smoke_phase


@pytest.mark.parametrize("phase", [1, 2, 3, 4])
def test_terminal_phase_gets_fresh_deadline_after_prior_phase_expired(phase):
    state = {"phase": phase - 1, "deadline": 10.0}

    begin_terminal_smoke_phase(state, phase, now=30.0)

    assert state["phase"] == phase
    assert state["deadline"] == 42.0
