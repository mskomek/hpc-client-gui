"""Native workspace teardown and localization regression coverage."""
import os
from pathlib import Path
import subprocess
import sys
from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from hpc_gui.jobs.workspace_lifecycle import JobsWorkspaceLifecycle


def test_jobs_explicit_close_disposes_all_followers_once():
    embedded, detached = Mock(), Mock()
    state = {"closed": False, "files_browser_closed": False,
             "outputs_pending_generations": {1}, "followers": {"x": embedded},
             "detached_followers": [detached]}
    bindings = SimpleNamespace(state=state, state_lock=RLock(),
                               timer=Mock(), files_browser=SimpleNamespace(_wx_host_close=Mock()),
                               refresh_labels=lambda: None, embedded=True, host=Mock())
    controller = JobsWorkspaceLifecycle(bindings)
    controller.close()
    controller.close()
    assert state["closed"]
    assert not state["outputs_pending_generations"]
    assert not state["followers"] and not state["detached_followers"]
    embedded.close.assert_called_once_with()
    detached.close.assert_called_once_with()
    bindings.timer.Stop.assert_called_once_with()


def test_destroy_event_does_not_close_workspace_when_native_handles_are_zero():
    state = {"closed": False}
    host = SimpleNamespace(GetHandle=lambda: 0)
    child = SimpleNamespace(GetHandle=lambda: 0)
    event = Mock()
    event.GetEventObject.return_value = child
    controller = JobsWorkspaceLifecycle(SimpleNamespace(state=state, host=host))

    controller.on_destroy(event)

    assert not state["closed"]
    event.Skip.assert_called_once_with()


@pytest.mark.gui
@pytest.mark.wx
@pytest.mark.subprocess
@pytest.mark.parametrize("surface", ["local", "remote", "ansys"])
def test_native_detached_workspace_destroy_and_live_language(tmp_path, surface):
    pytest.importorskip("wx")
    root = Path(__file__).resolve().parents[1]
    code = r"""
import sys
from pathlib import Path
from types import SimpleNamespace as NS
import wx
from hpc_gui.core import i18n
from hpc_gui.wx_local_files import show_local_files
from hpc_gui.wx_remote_files_view import show_remote_files
from hpc_gui.wx_ansys_view import build_ansys_frame
from hpc_gui.plugins.linter_tools import LinterTool
from hpc_gui.services.ansys_tool_presentation import AnsysToolPresentation

surface, config = sys.argv[1:]
i18n.set_language("en")
app = wx.App(False)
app.SetExitOnFrameDelete(False)
parent = wx.Frame(None)
parent.Show()
before = set(i18n._LANGUAGE_LISTENERS)
if surface == "local":
    show_local_files(parent, path=Path(config))
    host = next(w for w in wx.GetTopLevelWindows() if hasattr(w, "_wx_local_state"))
    state = host._wx_local_state
    ctrl = host._wx_local_controls
    column_key = "dirs.col_name"
    listing = ctrl["listing"]
elif surface == "remote":
    show_remote_files(parent, loader=lambda path: ())
    host = next(w for w in wx.GetTopLevelWindows() if hasattr(w, "_wx_remote_state"))
    state = host._wx_remote_state
    ctrl = host._wx_remote_controls
    column_key = "dirs.col_name"
    listing = ctrl["listing"]
else:
    finding = NS(code="FIXTURE001", severity=NS(value="warning"), line=2, column=1,
                 message="fixture warning", explanation="fixture explanation",
                 suggested_fix="fixture fix", source_url="", is_heuristic=False)
    sys.modules["_r16_ansys_fixture"] = NS(
        SUPPORTED_SUFFIXES={".jou"},
        lint_text=lambda text, file_name="": [finding] if file_name == "warn.jou" else [])
    tool = LinterTool("org.hpcclient.ansyslint", "1", "ANSYS", "", lambda **k: None, "_r16_ansys_fixture")
    host = build_ansys_frame(parent, AnsysToolPresentation(tool))
    ctrl = host._wx_ansys_controls
    host._wx_ansys_render(host._wx_ansys_model.lint_files([("fixture.jou", "text"), ("warn.jou", "text")]))
    state = None
    column_key = "ansyslint.col_file"
    listing = ctrl["results"]
    assert listing.GetItemCount() == 2
    listing.Select(0)
    wx.Yield()
listeners = set(i18n._LANGUAGE_LISTENERS) - before
assert listeners, surface
child = wx.Panel(host)
child.Destroy()
wx.Yield()
assert listeners <= i18n._LANGUAGE_LISTENERS
i18n.set_language("tr")
assert listing.GetColumn(0).GetText() == i18n.t(column_key), "column"
if surface == "ansys":
    assert ctrl["summary"].GetLabel() == i18n.t("ansyslint.summary_label").format(e=0,w=1,i=0), "summary"
    assert listing.GetItemText(0, 4) == i18n.t("ansyslint.no_findings"), "empty findings"
    assert listing.GetItemText(1, 3) == "FIXTURE001"
    assert listing.GetItemText(1, 4) == "fixture warning"
    assert listing.GetFirstSelected() == 0
    assert i18n.t("ansyslint.no_findings") in ctrl["detail"].GetValue()
host.Destroy()
wx.CallLater(250, app.ExitMainLoop)
app.MainLoop()
assert not (listeners & i18n._LANGUAGE_LISTENERS), "listener leaked"
if state is not None:
    assert state["closed"], "state not closed"
i18n.set_language("en")
parent.Destroy()
print("NATIVE_WORKSPACE_PASS", surface, flush=True)
"""
    env = dict(os.environ, HPC_GUI_CONFIG_ROOT=str(tmp_path / "config"), PYTHONUTF8="1")
    env["PYTHONPATH"] = os.pathsep.join([str(root / "src"), env.get("PYTHONPATH", "")])
    result = subprocess.run([sys.executable, "-u", "-X", "faulthandler", "-c", code,
                             surface, str(tmp_path)], cwd=root, env=env,
                            capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "NATIVE_WORKSPACE_PASS" in result.stdout
