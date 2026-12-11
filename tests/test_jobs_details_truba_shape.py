"""Job Details fill from TRUBA-shaped squeue, sacct and scontrol output.

The outputs mirror a real TRUBA (arf) session: the published TRUBA profile
lists jobs with a pipe-delimited squeue, lists history with a fixed-width
sacct that truncates names with '+', and answers scontrol with the
multi-line key=value block. Only fixture text is served; no cluster is used.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support.mock_ssh_server import MOCK_PASSWORD, MOCK_USERNAME, MockSSHServer, _MockShell  # noqa: E402

from hpc_gui.config import storage  # noqa: E402
from hpc_gui.services.slurm_ssh import SSHSlurmBackend  # noqa: E402
from hpc_gui.ssh.client import SSHClientWrapper, SSHConnInfo  # noqa: E402
from hpc_gui.wx_shell_jobs import _jobs_callbacks  # noqa: E402

JOB = "7164979"
WORKDIR = "/arf/scratch/mockuser/teknorot_v415_arch"
SCONTROL = f"""JobId={JOB} JobName=v415-cal12-independent-b
   UserId=mockuser(12608) GroupId=mockuser(12608) MCS_label=N/A
   Priority=100009 Nice=0 Account=mockuser QOS=normal
   JobState=RUNNING Reason=None Dependency=(null)
   Requeue=1 Restarts=0 BatchFlag=1 Reboot=0 ExitCode=0:0
   RunTime=03:01:46 TimeLimit=04:00:00 TimeMin=N/A
   SubmitTime=2026-12-08T20:25:45 EligibleTime=2026-12-09T14:56:31
   StartTime=2026-12-09T17:48:51 EndTime=2026-12-09T21:48:51 Deadline=N/A
   Partition=debug AllocNode:Sid=arf-ui4:3291108
   NodeList=barbun128
   BatchHost=barbun128
   NumNodes=1 NumCPUs=20 NumTasks=20 CPUs/Task=1 ReqB:S:C:T=0:0:*:*
   ReqTRES=cpu=20,mem=40000M,node=1,billing=20
   AllocTRES=cpu=20,mem=40000M,node=1,billing=20
   Command={WORKDIR}/scripts/worker.slurm
   WorkDir={WORKDIR}
   StdErr={WORKDIR}/logs/v415-{JOB}.out
   StdIn=/dev/null
   StdOut={WORKDIR}/logs/v415-{JOB}.out
   Power=
   TresPerNode=gres:gpu:1
"""
SQUEUE = f"{JOB}|debug|v415-cal12-independent-b|mockuser|RUNNING|3:01:46|1|20|barbun128\n"
SACCT_LIST = (
    "JobID           JobName      State    Elapsed     MaxRSS  AllocTRES \n"
    "------------ ---------- ---------- ---------- ---------- ---------- \n"
    f"{JOB}      v415-cal1+    RUNNING   03:01:46            billing=+ \n"
)
SACCT_JOB = f"{JOB}|RUNNING|03:01:46||cpu=20,mem=40000M,node=1,billing=20|0:0\n"
TEMPLATE = {
    "profile_id": "truba", "name": "TRUBA", "schema_version": 1, "scheduler": "slurm",
    "commands": {
        "squeue_command": 'squeue -h -u {user} -o "%i|%P|%j|%u|%T|%M|%D|%C|%R"',
        "sacct_command": "sacct -u {user} --format=JobID,JobName,State,Elapsed,MaxRSS,AllocTRES",
        "scontrol_command": "scontrol show job {job_id_q}",
        "active_job_ids_command": 'squeue -h -u {user} -o "%A"',
        "job_state_command": "sacct -n -X -j {job_id_q} -o State -P",
    },
}


SCONTROL_CALLS = []


def _respond(shell, command):
    if command.startswith("squeue") and "%A" in command:
        return 0, f"{JOB}\n", ""
    if command.startswith("squeue"):
        return 0, SQUEUE, ""
    if command.startswith("scontrol show job"):
        SCONTROL_CALLS.append(command)
        return 0, SCONTROL, ""
    if command.startswith("sacct -n -P -j") or command.startswith("sacct -n -X -j"):
        return 0, SACCT_JOB if "-P -j" in command else "RUNNING\n", ""
    if command.startswith("sacct"):
        # Accounting answers after scontrol, as it did on TRUBA: its partial,
        # fixed-width row must not erase what scontrol already filled.
        time.sleep(0.8)
        return 0, SACCT_LIST, ""
    return _ORIGINAL(shell, command)


_ORIGINAL = _MockShell.respond


def _pump(wx, app, until, timeout=10.0):
    deadline = time.monotonic() + timeout
    while not until() and time.monotonic() < deadline:
        app.ProcessPendingEvents()
        wx.SafeYield()
        wx.MilliSleep(10)
    return until()


@pytest.mark.gui
@pytest.mark.wx
def test_running_truba_job_fills_details(tmp_path, monkeypatch):
    wx = pytest.importorskip("wx")
    from hpc_gui.wx_jobs import show_jobs

    monkeypatch.setattr(_MockShell, "respond", _respond)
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
            profile = {"username": MOCK_USERNAME, "id": "truba-shape", "provider_template": TEMPLATE}
            state = {"session": {"slurm": SSHSlurmBackend(ssh), "profile": profile}}
            app = wx.App.Get() or wx.App(False)
            show_jobs(**_jobs_callbacks(state, None, None))
            frame = [w for w in wx.GetTopLevelWindows() if hasattr(w, "_wx_jobs_controls")][-1]
            controls = frame._wx_jobs_controls
            table = controls["jobs"]
            assert _pump(wx, app, lambda: any(
                table.GetItemText(i) == JOB for i in range(table.GetItemCount())))
            index = next(i for i in range(table.GetItemCount()) if table.GetItemText(i) == JOB)
            table.Select(index)
            event = wx.ListEvent(wx.wxEVT_LIST_ITEM_SELECTED, table.GetId())
            event.SetIndex(index)
            table.GetEventHandler().ProcessEvent(event)
            controls["notebook"].SetSelection(2)
            values = controls["detail_values"]
            filled = _pump(wx, app, lambda: values["workdir"].GetValue() == WORKDIR)
            for _ in range(250):
                app.ProcessPendingEvents()
                wx.SafeYield()
                wx.MilliSleep(10)
            snapshot = {key: control.GetValue() for key, control in values.items()}
            assert filled, snapshot
            assert snapshot["job_id"] == JOB, snapshot
            assert snapshot["state"] == "RUNNING", snapshot
            assert snapshot["partition"] == "debug", snapshot
            assert snapshot["stdout_path"].endswith(f"v415-{JOB}.out"), snapshot
            assert snapshot["name"] == "v415-cal12-independent-b", snapshot
            assert snapshot["workdir"] == WORKDIR, snapshot

            # A page change inside the nested output-channel notebook bubbles
            # to the workspace notebook; it must not be read as "Details opened".
            before = len(SCONTROL_CALLS)
            channels = controls["output_channel_notebook"]
            nested = wx.BookCtrlEvent(wx.wxEVT_NOTEBOOK_PAGE_CHANGED, channels.GetId(), 2, 0)
            nested.SetEventObject(channels)
            channels.GetEventHandler().ProcessEvent(nested)
            for _ in range(100):
                app.ProcessPendingEvents()
                wx.SafeYield()
                wx.MilliSleep(10)
            assert len(SCONTROL_CALLS) == before
            assert values["workdir"].GetValue() == WORKDIR
        finally:
            storage.set_hide_finished_jobs_enabled(previous_hide_finished)
            if frame is not None:
                frame.Destroy()
            ssh.close()
