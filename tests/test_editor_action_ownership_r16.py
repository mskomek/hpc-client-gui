"""Session-pinned editor commands and deferred terminal dispatch regressions."""
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from hpc_gui.services.editor_controller import DocumentModel
from hpc_gui.wx_shell_files import _editor_action_factory
from hpc_gui.wx_shell_terminal import _run_shell_in_terminal


def _session():
    return {"profile_name": "fixture", "profile": {"name": "fixture", "host": "localhost",
            "port": 22, "username": "fixture"}, "files": Mock(), "slurm": Mock(),
            "ssh": Mock()}


@pytest.mark.parametrize("action", ["save_remote", "on_run", "on_submit", "target_exists"])
@pytest.mark.parametrize("switch", ["same-profile", "disconnected", "generation"])
def test_captured_editor_actions_refuse_retired_owner(action, switch):
    old, new = _session(), _session()
    state = {"session": old, "generation": 1}
    doc = DocumentModel("/fixture/job.sh", "echo fixture", "echo fixture", False,
                        session_key="fixture|localhost|22|fixture")
    actions = _editor_action_factory(state)(doc)
    if switch == "same-profile":
        state.update(session=new, generation=2)
    elif switch == "disconnected":
        state.update(session=None, generation=2)
    else:
        state["generation"] = 2
    args = (doc.path, doc.content) if action == "save_remote" else (
        (doc.path,) if action == "target_exists" else (doc,))
    with pytest.raises(RuntimeError):
        actions[action](*args)
    for session in (old, new):
        assert session["files"].mock_calls == []
        assert session["slurm"].mock_calls == []
        assert session["ssh"].mock_calls == []


@pytest.mark.parametrize("action", ["on_run", "on_submit"])
def test_switch_during_local_upload_blocks_follow_on_command(action):
    old, new = _session(), _session()
    state = {"session": old, "generation": 1}
    def upload(*args):
        state.update(session=new, generation=2)
    old["files"].upload.side_effect = upload
    state["run_shell_in_terminal"] = Mock()
    doc = DocumentModel("fixture.sh", "#!/bin/bash\necho fixture", "", True)
    actions = _editor_action_factory(state)(doc)
    with pytest.raises(RuntimeError):
        actions[action](doc)
    old["files"].upload.assert_called_once()
    state["run_shell_in_terminal"].assert_not_called()
    old["slurm"].sbatch.assert_not_called()
    old["ssh"].send_shell_text.assert_not_called()
    assert new["ssh"].mock_calls == new["slurm"].mock_calls == []


def test_terminal_dispatch_rechecks_owner_after_window_creation(monkeypatch):
    old, new = _session(), _session()
    state = {"session": old, "generation": 1}
    parent = Mock()
    parent.IsBeingDeleted.return_value = False
    wx = SimpleNamespace(IsMainThread=lambda: True,
                         Window=SimpleNamespace(FindWindowById=lambda _: parent))
    monkeypatch.setitem(sys.modules, "wx", wx)
    def show(*args, **kwargs):
        state.update(session=new, generation=2)
    monkeypatch.setattr("hpc_gui.wx_terminal.show_terminal", show)
    with pytest.raises(RuntimeError):
        _run_shell_in_terminal(state, parent, None, ["/fixture/job.sh"])
    old["ssh"].send_shell_text.assert_not_called()
    new["ssh"].send_shell_text.assert_not_called()


def test_terminal_dispatch_does_not_send_when_parent_destroyed(monkeypatch):
    old = _session()
    state = {"session": old, "generation": 1}
    monkeypatch.setitem(sys.modules, "wx", SimpleNamespace(
        IsMainThread=lambda: True, Window=SimpleNamespace(FindWindowById=lambda _: None)))
    with pytest.raises(RuntimeError):
        _run_shell_in_terminal(state, Mock(), None, ["/fixture/job.sh"])
    old["ssh"].send_shell_text.assert_not_called()
