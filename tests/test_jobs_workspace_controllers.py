from types import SimpleNamespace

from hpc_gui.jobs.job_list_controller import JobListBindings, JobListController
from hpc_gui.jobs.output_request_coordinator import OutputRequestBindings, OutputRequestCoordinator


class _Wx:
    LIST_STATE_SELECTED = 1


class _ColumnEvent:
    def __init__(self, column):
        self.column = column
        self.skipped = False

    def GetColumn(self):
        return self.column

    def Skip(self):
        self.skipped = True


class _Table:
    def __init__(self):
        self.rows = []
        self.selected = set()

    def GetItemCount(self):
        return len(self.rows)

    def GetItemText(self, index, column=0):
        return self.rows[index][column]

    def GetItemState(self, index, _mask):
        return int(index in self.selected)

    def DeleteAllItems(self):
        self.rows.clear()
        self.selected.clear()

    def InsertItem(self, _index, value):
        self.rows.append([value] + [""] * 7)
        return len(self.rows) - 1

    def SetItem(self, index, column, value):
        self.rows[index][column] = value

    def Select(self, index):
        self.selected.add(index)

    def SetItemState(self, index, _state, _mask):
        self.selected.add(index)


class _Control:
    def __init__(self, value=False):
        self.value = value
        self.enabled = None
        self.shown = None

    def GetValue(self):
        return self.value

    def Enable(self, value):
        self.enabled = value

    def Show(self, value):
        self.shown = value


class _Sizer:
    def Layout(self):
        pass


def _job_list_harness(*, selected_job="", hide_finished=False):
    table = _Table()
    filter_field = _Control("")
    empty_label = _Control()
    cancel_button = _Control()
    state = {
        "raw_items": [], "items": [], "filter_query": "", "sort_key": "",
        "sort_reverse": False, "selected_job": selected_job,
        "bulk_selected_job_ids": set(), "rendering_jobs": False,
    }
    controller = JobListController(JobListBindings(
        state=state, table=table, page_sizer=_Sizer(), empty_label=empty_label,
        cancel_button=cancel_button, hide_finished=_Control(hide_finished),
        filter_field=filter_field,
        column_keys=("job_id", "name", "state", "partition", "elapsed", "nodes", "cpus", "reason"),
        wx=_Wx(),
    ))
    return controller, state, table, filter_field, empty_label, cancel_button


def _selected_job_ids(table):
    return {
        table.GetItemText(index, 0)
        for index in range(table.GetItemCount())
        if table.GetItemState(index, _Wx.LIST_STATE_SELECTED)
    }


def test_job_list_controller_filters_and_renders_selected_active_job():
    table = _Table()
    state = {
        "raw_items": [], "items": [], "filter_query": "", "sort_key": "",
        "sort_reverse": False, "selected_job": "1", "bulk_selected_job_ids": {"1"},
        "rendering_jobs": False,
    }
    controller = JobListController(JobListBindings(
        state=state, table=table, page_sizer=_Sizer(), empty_label=_Control(),
        cancel_button=_Control(), hide_finished=_Control(True),
        filter_field=_Control(), column_keys=("job_id",), wx=_Wx(),
    ))
    controller.render_items([
        {"id": "2", "name": "finished", "state": "COMPLETED"},
        {"id": "1", "name": "active", "state": "RUNNING"},
    ])

    assert [row[0] for row in table.rows] == ["1"]
    assert table.rows[0][1:3] == ["active", "RUNNING"]
    assert table.selected == {0}
    assert state["items"][0]["id"] == "1"
    assert state["bulk_selected_job_ids"] == {"1"}


def test_output_requests_coalesce_force_and_reject_stale_selection():
    state = {
        "closed": False, "selected_job": "123", "selected_generation": 4,
        "provider_generation": 2, "outputs_active_generations": set(),
        "outputs_pending_generations": {}, "outputs_requests": 0,
        "outputs_in_flight": False, "outputs_request_id": 0, "outputs_generation": 0,
    }
    store = SimpleNamespace(generation=7)
    session_generation = [9]
    coordinator = OutputRequestCoordinator(OutputRequestBindings(
        state=state, selected_job_store=store, lock=__import__("threading").Lock(),
        session_generation=lambda: session_generation[0],
    ))
    owner = coordinator.owner("123")

    assert coordinator.begin(owner, False) == (1, 1)
    assert coordinator.begin(owner, True) is None
    assert state["outputs_pending_generations"][owner] is True
    assert coordinator.finish(owner) == (True, True)
    assert state["outputs_in_flight"] is False

    stale = coordinator.owner("123")
    state["selected_job"] = "456"
    session_generation[0] += 1
    assert coordinator.is_current(stale) is False
    assert coordinator.begin(stale, False) == (2, 2)
    assert coordinator.finish(stale) == (False, None)


def test_job_list_controller_filters_case_insensitively_and_shows_empty_state():
    controller, state, table, filter_field, empty_label, cancel_button = _job_list_harness(
        selected_job="1002", hide_finished=False,
    )
    controller.render_items([
        {"id": "1001", "name": "alpha", "state": "RUNNING"},
        {"id": "1002", "name": "Beta", "state": "COMPLETED"},
        {"id": "1003", "name": "beta-logs", "state": "PENDING"},
    ])

    filter_field.value = "BETA"
    controller.on_filter_changed()

    assert {row[0] for row in table.rows} == {"1002", "1003"}
    assert {row[2] for row in table.rows} == {"COMPLETED", "PENDING"}
    assert _selected_job_ids(table) == {"1002"}
    assert state["filter_query"] == "BETA"

    filter_field.value = "no-matching-job"
    controller.on_filter_changed()
    assert table.rows == []
    assert empty_label.shown is True
    assert cancel_button.enabled is False


def test_job_list_controller_sorts_and_keeps_selection_after_column_clicks():
    controller, state, table, _filter, _empty, _cancel = _job_list_harness()
    controller.render_items([
        {"id": "2", "name": "zeta", "state": "RUNNING"},
        {"id": "10", "name": "alpha", "state": "RUNNING"},
        {"id": "3", "name": "beta", "state": "RUNNING"},
    ])
    table.Select(next(index for index, row in enumerate(table.rows) if row[0] == "3"))

    first_click = _ColumnEvent(1)
    controller.on_column_click(first_click)
    assert [row[1] for row in table.rows] == ["alpha", "beta", "zeta"]
    assert state["sort_key"] == "name"
    assert state["sort_reverse"] is False
    assert _selected_job_ids(table) == {"3"}
    assert first_click.skipped is True

    controller.on_column_click(_ColumnEvent(1))
    assert [row[1] for row in table.rows] == ["zeta", "beta", "alpha"]
    assert state["sort_reverse"] is True
    assert _selected_job_ids(table) == {"3"}


def test_job_list_controller_refresh_preserves_selected_job_identity():
    controller, state, table, _filter, _empty, _cancel = _job_list_harness()
    controller.render_items([
        {"id": "2", "name": "two", "state": "RUNNING"},
        {"id": "10", "name": "ten", "state": "RUNNING"},
    ])
    table.Select(next(index for index, row in enumerate(table.rows) if row[0] == "10"))

    controller.render_items([
        {"id": "10", "name": "ten-updated", "state": "COMPLETED"},
        {"id": "2", "name": "two", "state": "RUNNING"},
    ])

    assert _selected_job_ids(table) == {"10"}
    assert "10" in state["bulk_selected_job_ids"]
    selected_row = next(row for row in table.rows if row[0] == "10")
    assert selected_row[1:3] == ["ten-updated", "COMPLETED"]
