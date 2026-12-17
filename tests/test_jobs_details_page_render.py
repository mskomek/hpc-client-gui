"""GUI coverage for selected-job details, panes, filtering, and relabeling."""

from __future__ import annotations

import time

import pytest

wx = pytest.importorskip("wx")

from hpc_gui.core.i18n import current_language, set_language
from hpc_gui.services.raw_command_result import RawCommandResult
from hpc_gui.wx_jobs import build_jobs_panel


RAW = """JobId=12601 JobName=sample-job UserId=user01(12601) Account=user01 QOS=normal
JobState=RUNNING Reason=None Dependency=(null) Priority=100 Restarts=0
RunTime=01:08:31 TimeLimit=04:00:00 SubmitTime=2026-12-10T09:00:00
EligibleTime=2026-12-10T09:05:00 StartTime=2026-12-10T10:00:00 EndTime=2026-12-10T14:00:00
Partition=debug NumNodes=1 NumCPUs=10 NumTasks=10 CPUs/Task=1 NodeList=akya3 BatchHost=akya3
ReqTRES=cpu=10,mem=20000M,node=1 AllocTRES=cpu=10,mem=20000M,node=1 MinMemoryCPU=2000M
TresPerNode=gres:gpu:1 Command=/arf/scratch/user01/project/run.slurm
WorkDir=/arf/scratch/user01/project StdOut=/arf/scratch/user01/project/run.out
StdErr=/arf/scratch/user01/project/run.out StdIn=N/A MysteryField=retained"""

@pytest.fixture(autouse=True)
def _english_ui():
    from hpc_gui.core.i18n import current_language, set_language
    previous = current_language()
    set_language("en")
    yield
    set_language(previous)


def _pump(app, until, timeout=5):
    end = time.monotonic() + timeout
    while not until() and time.monotonic() < end:
        app.ProcessPendingEvents()
        wx.SafeYield()
        wx.MilliSleep(10)
    return until()


@pytest.mark.gui
@pytest.mark.wx
def test_selected_job_details_render_filter_and_relabel():
    app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    panel = build_jobs_panel(
        frame, list_jobs=lambda: [
            {"id":"12601", "name":"sample-job", "state":"RUNNING", "partition":"debug", "elapsed":"01:08:31", "nodes":"1", "cpus":"10"},
            {"id":"12602", "name":"second-job", "state":"PENDING", "partition":"debug"},
        ],
        read_output=lambda _job: {"stdout":"", "stderr":""},
        show_job_details=lambda job_id, *_args: RAW.replace("12601", str(job_id)),
    )
    original_language = current_language()
    frame.Show()
    wx.Yield()
    try:
        controls = panel._wx_jobs_controls
        table = controls["jobs"]
        assert _pump(app, lambda: table.GetItemCount() == 2)
        table.Select(0)
        event = wx.ListEvent(wx.wxEVT_LIST_ITEM_SELECTED, table.GetId())
        event.SetIndex(0)
        table.GetEventHandler().ProcessEvent(event)
        values = controls["detail_values"]
        assert _pump(app, lambda: values["workdir"].GetValue() == "/arf/scratch/user01/project")
        detail_page = controls["details_page_model"]
        assert _pump(app, lambda: detail_page.raw_output.GetValue() == RAW)
        assert not detail_page.raw_output_box.IsExpanded()
        assert values["memory"].GetValue() == "19.5 GiB (2000M / CPU)"
        assert values["gpu"].GetValue() == "GPU × 1"
        assert values["stderr_path"].GetValue() == "Same file as StdOut"
        assert values["nodelist"].GetValue() == "akya3"
        for key, control in values.items():
            assert not control.IsMultiLine(), key
            assert not control.GetWindowStyleFlag() & wx.HSCROLL, key
        controls["collapse_accounting"]()
        controls["collapse_advanced"]()
        assert controls["accounting_box"].IsExpanded()
        assert controls["advanced_box"].IsExpanded()
        controls["collapse_accounting"]()
        controls["collapse_advanced"]()
        assert not controls["accounting_box"].IsExpanded()
        assert not controls["advanced_box"].IsExpanded()
        search = detail_page.all_fields_search
        search.SetValue("MysteryField")
        wx.Yield()
        filtered = detail_page.all_fields_table
        assert filtered.GetItemCount() == 1
        assert filtered.GetItemText(0) == "MysteryField"
        set_language("tr")
        old_label = controls["detail_labels"]["state"].GetLabel()
        assert detail_page.raw_output_box.GetLabel() == "Ham çıktı"
        set_language("en")
        assert controls["detail_labels"]["state"].GetLabel() != old_label
        assert controls["detail_labels"]["state"].GetLabel() == "State"
        table.Select(1)
        next_event = wx.ListEvent(wx.wxEVT_LIST_ITEM_SELECTED, table.GetId())
        next_event.SetIndex(1)
        table.GetEventHandler().ProcessEvent(next_event)
        assert detail_page.raw_output.GetValue() == ""
    finally:
        set_language(original_language)
        frame.Destroy()
        wx.Yield()


@pytest.mark.gui
@pytest.mark.wx
def test_raw_output_shows_stderr_and_nonzero_exit_code():
    app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    panel = build_jobs_panel(
        frame,
        list_jobs=lambda: [{"id": "12601", "name": "sample-job", "state": "RUNNING"}],
        read_output=lambda _job: {"stdout": "", "stderr": ""},
        show_job_details=lambda *_args: RawCommandResult.from_response(
            source_id="scontrol", command="scontrol show job 12601",
            stdout="JobId=12601 JobName=sample-job JobState=RUNNING",
            stderr="scheduler unavailable", exit_code=2,
        ),
    )
    frame.Show()
    wx.Yield()
    try:
        controls = panel._wx_jobs_controls
        table = controls["jobs"]
        assert _pump(app, lambda: table.GetItemCount() == 1)
        table.Select(0)
        event = wx.ListEvent(wx.wxEVT_LIST_ITEM_SELECTED, table.GetId())
        event.SetIndex(0)
        table.GetEventHandler().ProcessEvent(event)
        raw = controls["details_page_model"].raw_output
        assert _pump(app, lambda: "scheduler unavailable" in raw.GetValue())
        assert raw.GetValue().startswith("JobId=12601")
        assert "stderr\nscheduler unavailable" in raw.GetValue()
        assert "Exit code: 2" in raw.GetValue()
    finally:
        frame.Destroy()
        wx.Yield()

