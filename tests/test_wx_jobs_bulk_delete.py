import time
from threading import Event

import pytest

wx = pytest.importorskip("wx")

from hpc_gui.wx_jobs import build_jobs_panel
from hpc_gui import wx_jobs


def _pump(app, predicate, timeout=8):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.ProcessPendingEvents()
        wx.SafeYield()
        if predicate():
            return True
        wx.MilliSleep(10)
    return predicate()


@pytest.mark.gui
@pytest.mark.wx
@pytest.mark.regression
def test_jobs_table_supports_bulk_delete_without_changing_primary_selection(monkeypatch, wx_app):
    app = wx_app
    deleted = []
    rows = [
        {"job_id": "101", "name": "first", "state": "COMPLETED"},
        {"job_id": "102", "name": "second", "state": "FAILED"},
    ]
    frame = wx.Frame(None)
    panel = build_jobs_panel(frame,
        list_jobs=lambda: list(rows), read_output=lambda _job: "",
        cancel=lambda _job: "", generation=lambda: 1,
        delete_job_details=lambda job_ids: deleted.extend(job_ids) or len(job_ids),
    )
    controls = panel._wx_jobs_controls
    jobs = controls["jobs"]
    try:
        assert _pump(app, lambda: jobs.GetItemCount() == 2)
        assert not jobs.GetWindowStyleFlag() & wx.LC_SINGLE_SEL
        jobs.SetItemState(0, wx.LIST_STATE_SELECTED, wx.LIST_STATE_SELECTED)
        jobs.SetItemState(1, wx.LIST_STATE_SELECTED, wx.LIST_STATE_SELECTED)
        panel._wx_jobs_state["bulk_selected_job_ids"] = {"101", "102"}
        panel._wx_jobs_state["selected_job"] = "101"
        monkeypatch.setattr(wx, "MessageBox", lambda *_args, **_kwargs: wx.YES)
        controls["delete_selected_details"]()
        assert set(deleted) == {"101", "102"}
        assert panel._wx_jobs_state["selected_job"] == ""
    finally:
        frame.Destroy()
        app.ProcessPendingEvents()


@pytest.mark.gui
@pytest.mark.wx
@pytest.mark.regression
def test_jobs_refresh_result_is_not_posted_after_owner_destruction(monkeypatch, wx_app):
    app = wx_app
    entered = Event()
    release = Event()
    checked = Event()
    posted = []
    original_post = wx_jobs.call_after_if_alive

    def delayed_list_jobs():
        entered.set()
        assert release.wait(3)
        return []

    def observe_post(*args, **kwargs):
        posted.append(original_post(*args, **kwargs))
        checked.set()
        return posted[-1]

    monkeypatch.setattr(wx_jobs, "call_after_if_alive", observe_post)
    frame = wx.Frame(None)
    build_jobs_panel(frame, list_jobs=delayed_list_jobs)
    frame_destroyed = False
    try:
        assert entered.wait(2)
        frame.Close(True)
        frame_destroyed = True
        for _ in range(3):
            app.ProcessPendingEvents()
            wx.YieldIfNeeded()
            wx.MilliSleep(5)
        release.set()
        assert checked.wait(2)
        assert posted == [False]
    finally:
        release.set()
        if not frame_destroyed:
            frame.Close(True)
        app.ProcessPendingEvents()
