"""Queue refreshes must not wipe output paths resolved from job details."""

from types import SimpleNamespace

from hpc_gui.jobs.jobs_refresh_controller import JobsRefreshController
from hpc_gui.services.selected_job_context import SelectedJobStore


def _controller(store):
    controller = JobsRefreshController.__new__(JobsRefreshController)
    controller.bindings = SimpleNamespace(
        state={"selected_job": "4"},
        model=SimpleNamespace(selected_job_store=store, _job_states={}),
        cancel_button=SimpleNamespace(Enable=lambda _enabled: None),
        cancel=None,
    )
    return controller


def _queue_row(**extra):
    row = {
        "id": "4", "name": "accept-hello", "state": "RUNNING", "partition": "debug",
        "elapsed": "0:07", "nodes": "1", "cpus": "1", "reason": "node1",
    }
    row.update(extra)
    return row


def test_blank_queue_paths_keep_detail_paths():
    store = SelectedJobStore()
    store.select(job_id="4")
    store.update(
        workdir="/home/accept",
        stdout_path="/home/accept/hello-4.out",
        stderr_path="/home/accept/hello-4.out",
    )

    _controller(store)._apply_selected_metadata([_queue_row()])

    context = store.context
    assert context.state == "RUNNING"
    assert context.workdir == "/home/accept"
    assert context.stdout_path == "/home/accept/hello-4.out"
    assert context.stderr_path == "/home/accept/hello-4.out"


def test_queue_paths_still_update_when_present():
    store = SelectedJobStore()
    store.select(job_id="4")
    store.update(stdout_path="/home/accept/old.out")

    _controller(store)._apply_selected_metadata(
        [_queue_row(stdout_path="/scratch/new-4.out", workdir="/scratch")]
    )

    assert store.context.stdout_path == "/scratch/new-4.out"
    assert store.context.workdir == "/scratch"
