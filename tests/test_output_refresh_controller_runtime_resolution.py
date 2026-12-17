"""Regression coverage for runtime output path and terminal status refreshes."""

from types import SimpleNamespace

from hpc_gui.core.i18n import load_language, t
from hpc_gui.jobs.output_channels_controller import (
    OutputChannelBindings,
    OutputChannelController,
)
from hpc_gui.jobs.output_refresh_controller import (
    OutputRefreshBindings,
    OutputRefreshController,
)
from hpc_gui.services.output_channel_resolver import OutputChannelDefinition, OutputResolver
from hpc_gui.services.output_follower import OutputFollower, OutputFollowerState
from hpc_gui.services.selected_job_context import SelectedJobStore


class _Value:
    def __init__(self, value=""):
        self.value = value

    def SetValue(self, value):
        self.value = value

    def GetValue(self):
        return self.value


class _Label(_Value):
    def SetLabel(self, value):
        self.value = value

    def GetLabel(self):
        return self.value

    def Show(self, show=True):
        self.shown = show

    def Hide(self):
        self.shown = False


class _Notebook:
    def GetPageCount(self):
        return 0


class _ImmediateThread:
    def __init__(self, *, target, daemon):
        self.target = target

    def start(self):
        self.target()


def test_single_channel_refresh_uses_runtime_path_and_terminal_status(monkeypatch):
    import hpc_gui.jobs.output_refresh_controller as refresh_module

    load_language("en")
    monkeypatch.setattr(refresh_module, "Thread", _ImmediateThread)
    store = SelectedJobStore()
    store.select(job_id="4")
    model = SimpleNamespace(selected_job_store=store)
    definition = OutputChannelDefinition(
        id="stdout", role="stdout", label_en="Standard Output",
        resolver="slurm.stdout", order=0,
    )
    state = {"output_channel_defs": [definition], "followers": {}}
    path = _Value()
    status = _Label()
    text = _Value()
    follower = OutputFollower(OutputFollowerState(
        tracking_id="stdout", channel_id="stdout", job_id="4", generation=store.generation,
        label="Standard Output", path="slurm-4.out", origin="provider", roles=("stdout",),
    ))
    state["followers"]["stdout"] = follower
    path_bindings = OutputChannelBindings(
        wx=None, state=state, model=model, resolver=OutputResolver(), notebook=_Notebook(),
        no_channels_label=_Label(), channels={"stdout": text}, paths={"stdout": path},
        paused={"stdout": False}, follow={"stdout": True}, pause_buttons={},
        status={"stdout": status}, status_keys={}, path_labels={}, offsets={},
        in_flight={}, waiting={},
    )
    channel_controller = OutputChannelController(path_bindings)
    initial = channel_controller.resolve_channels()
    assert initial[0].path == "slurm-4.out"
    channel_controller.ensure_tabs(initial)

    store.update(
        state="COMPLETED", workdir="/home/accept",
        stdout_path="/home/accept/hello-4.out",
    )
    read_paths = []

    def read_output(path):
        read_paths.append(path)
        return "tick 1\n"

    refresh_state = {
        **state, "selected_job": "4", "outputs_request_id": 7,
        "outputs_generation": 3, "closed": False, "minimized": False,
        "follow_calls": 0,
    }
    output_controller = OutputRefreshController(OutputRefreshBindings(
        state=refresh_state, state_lock=None, model=model,
        begin_request=lambda _owner, _force: (7, 3),
        finish_request=lambda _owner: (True, None), output_owner=lambda job: (job,),
        set_status=channel_controller.set_status,
        ensure_tabs=channel_controller.ensure_tabs,
        resolve_channels=channel_controller.resolve_channels,
        update_visibility=lambda: None, post=lambda callback, *args: callback(*args),
        read_output=None, remote_reader=read_output, remote_statter=None,
        kwargs={}, channels=path_bindings.channels, paused=path_bindings.paused,
        follow=path_bindings.follow, offsets=path_bindings.offsets,
        waiting=path_bindings.waiting, status=path_bindings.status,
        pause_buttons={}, auto_scroll=_Value(False), refresh_button=SimpleNamespace(Enable=lambda _v: None),
        pause_all_button=SimpleNamespace(SetLabel=lambda _v: None),
    ))

    output_controller.refresh_single_channel("stdout")

    assert path.GetValue() == "/home/accept/hello-4.out"
    assert read_paths == ["/home/accept/hello-4.out"]
    assert status.GetLabel() == f"{t('jobs_outputs.status')}: {t('jobs_outputs.status_completed')}"
