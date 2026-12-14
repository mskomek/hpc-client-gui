"""Auto refresh polls the scheduler at the configured interval, not every tick (F4)."""

from __future__ import annotations

from types import SimpleNamespace

import hpc_gui.jobs.workspace_lifecycle as lifecycle_module
from hpc_gui.jobs.workspace_lifecycle import JobsWorkspaceLifecycle


def _lifecycle(monkeypatch, interval=15):
    clock = {"now": 1000.0}
    monkeypatch.setattr(lifecycle_module.time, "monotonic", lambda: clock["now"])
    monkeypatch.setattr(
        "hpc_gui.config.storage.get_jobs_outputs_refresh_interval_seconds", lambda: interval,
    )
    calls = []
    bindings = SimpleNamespace(
        host=SimpleNamespace(GetId=lambda: 1),
        actions=SimpleNamespace(refresh_jobs=lambda event=None: calls.append(clock["now"])),
        state={},
        auto_refresh=SimpleNamespace(GetValue=lambda: True),
        notebook=SimpleNamespace(GetCurrentPage=lambda: None),
        outputs_page=object(),
    )
    return JobsWorkspaceLifecycle(bindings), clock, calls


def test_one_second_ticks_do_not_poll_scheduler_every_second(monkeypatch):
    lifecycle, clock, calls = _lifecycle(monkeypatch, interval=15)

    for _ in range(30):
        lifecycle.tick(None)
        clock["now"] += 1.0

    assert calls == [1000.0, 1015.0]


def test_interval_has_a_safe_floor(monkeypatch):
    lifecycle, clock, calls = _lifecycle(monkeypatch, interval=1)

    for _ in range(10):
        lifecycle.tick(None)
        clock["now"] += 1.0

    assert calls == [1000.0, 1005.0]


def test_window_refresh_postpones_the_first_automatic_poll(monkeypatch):
    """Opening the window already queries the scheduler; the next tick must not repeat it."""
    import threading

    import hpc_gui.jobs.jobs_refresh_controller as controller_module
    from hpc_gui.jobs.jobs_refresh_controller import JobsRefreshBindings, JobsRefreshController

    lifecycle, clock, calls = _lifecycle(monkeypatch, interval=15)
    monkeypatch.setattr(controller_module.time, "monotonic", lambda: clock["now"])
    fetched = threading.Event()
    state = lifecycle.bindings.state
    state.update(minimized=False, closed=False, in_flight=False, jobs_refresh_seq=0,
                 jobs_refresh=SimpleNamespace(begin=lambda: None))
    controller = JobsRefreshController(JobsRefreshBindings(
        list_jobs=lambda: fetched.set() or [], state=state, state_lock=threading.Lock(), model=None,
        post=lambda *args: None, generation=None, refresh_label=SimpleNamespace(SetLabel=lambda _t: None),
        render_items=lambda *a: None, cancel_button=None, cancel=None, final_state=None,
    ))

    controller.refresh_jobs()  # the refresh the window runs when it opens
    assert fetched.wait(5)
    for _ in range(20):
        clock["now"] += 1.0
        lifecycle.tick(None)

    assert calls == [1015.0]
