"""Job Details fields are filled from the live queue and scontrol (F9/F10)."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support.mock_ssh_server import MOCK_PASSWORD, MOCK_USERNAME, MockSSHServer  # noqa: E402

from hpc_gui.config import storage  # noqa: E402
from hpc_gui.services.slurm_ssh import SSHSlurmBackend  # noqa: E402
from hpc_gui.ssh.client import SSHClientWrapper, SSHConnInfo  # noqa: E402
from hpc_gui.wx_shell_jobs import _jobs_callbacks  # noqa: E402


def _pump(wx, app, until, timeout=10.0):
    deadline = time.monotonic() + timeout
    while not until() and time.monotonic() < deadline:
        app.ProcessPendingEvents()
        wx.SafeYield()
        wx.MilliSleep(10)
    return until()


@pytest.mark.gui
@pytest.mark.wx
def test_selected_job_details_show_queue_and_scontrol_fields(tmp_path):
    wx = pytest.importorskip("wx")
    from hpc_gui.wx_jobs import show_jobs

    with MockSSHServer(tmp_path) as server:
        ssh = SSHClientWrapper()
        ssh.connect(SSHConnInfo(
            host="127.0.0.1", port=server.port, username=MOCK_USERNAME,
            password=MOCK_PASSWORD, host_key_policy="accept-new",
            known_hosts_path=str(tmp_path / "known_hosts"),
        ))
        previous_hide_finished = storage.get_hide_finished_jobs_enabled()
        storage.set_hide_finished_jobs_enabled(False)
        frame = None
        try:
            state = {"session": {
                "slurm": SSHSlurmBackend(ssh),
                "profile": {"username": MOCK_USERNAME, "id": "mock-details"},
            }}
            callbacks = _jobs_callbacks(state, None, None)
            app = wx.App.Get() or wx.App(False)
            show_jobs(**callbacks)
            frame = [w for w in wx.GetTopLevelWindows() if hasattr(w, "_wx_jobs_controls")][-1]
            controls = frame._wx_jobs_controls
            table = controls["jobs"]
            assert _pump(wx, app, lambda: table.GetItemCount() >= 2)
            index = next(i for i in range(table.GetItemCount()) if table.GetItemText(i) == "12345")
            table.Select(index)
            event = wx.ListEvent(wx.wxEVT_LIST_ITEM_SELECTED, table.GetId())
            event.SetIndex(index)
            table.GetEventHandler().ProcessEvent(event)
            controls["notebook"].SetSelection(2)
            values = controls["detail_values"]
            assert _pump(wx, app, lambda: values["workdir"].GetValue() == "/work/mockjob")
            for _ in range(20):
                app.ProcessPendingEvents()
                wx.SafeYield()
                wx.MilliSleep(10)

            assert values["job_id"].GetValue() == "12345"
            assert values["name"].GetValue() == "mockjob"
            assert values["state"].GetValue() == "RUNNING"
            assert values["partition"].GetValue() == "short"
            raw = frame._wx_jobs_state.get("raw_details_result")
            assert raw is not None and raw.exit_code == 0
            # The Raw viewer's Refresh re-runs the query; it must not turn a
            # successful response into an error.
            refreshed = frame._wx_jobs_refresh_raw_job_details()
            assert refreshed.exit_code == 0 and not refreshed.stderr
            assert "JobId=12345" in refreshed.stdout
        finally:
            storage.set_hide_finished_jobs_enabled(previous_hide_finished)
            if frame is not None:
                frame.Destroy()
                # Let wx really delete the window: on wxGTK a missed destroy
                # event left the refresh timer firing at it (segfault).
                for _ in range(60):
                    app.ProcessPendingEvents()
                    wx.SafeYield()
                    wx.MilliSleep(10)
            ssh.close()
