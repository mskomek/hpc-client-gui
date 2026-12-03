"""Queued transfer progress stays bounded and ordered ahead of completion."""

from types import SimpleNamespace

from hpc_gui import _wx_transfer_common as common


def test_progress_updates_coalesce_to_latest_sample_per_owner_and_item():
    callbacks = []
    delivered = []
    state = {"controller": object()}
    owner = state["controller"]
    item = object()

    def post(callback):
        callbacks.append(callback)
        return True

    def deliver(*args):
        delivered.append(args)

    common.queue_progress(state, post, deliver, item, 1, 10, owner=owner, now=1)
    common.queue_progress(state, post, deliver, item, 9, 10, owner=owner, now=2)

    assert len(callbacks) == 1
    callbacks.pop()()
    assert delivered == [(item, 9, 10, owner, 2)]
    assert state["progress_dispatch_scheduled"] is False


def test_flush_delivers_pending_progress_before_terminal_event():
    callbacks = []
    events = []
    state = {"controller": "current"}
    item = object()

    common.queue_progress(
        state,
        lambda callback: callbacks.append(callback) or True,
        lambda *args: events.append(("progress", *args)),
        item,
        5,
        10,
        owner="current",
        now=3,
    )
    common.flush_pending_progress(
        state,
        lambda *args: events.append(("progress", *args)),
        item,
        owner="current",
    )
    events.append(("complete", item))

    assert [event[0] for event in events] == ["progress", "complete"]
    assert not state["pending_progress"]


def test_closed_or_superseded_controller_drops_queued_progress():
    callbacks = []
    delivered = []
    owner = object()
    state = {"controller": owner}
    item = object()

    common.queue_progress(
        state,
        lambda callback: callbacks.append(callback) or True,
        lambda *args: delivered.append(args),
        item,
        1,
        2,
        owner=owner,
    )
    state["controller"] = object()
    callbacks.pop()()
    assert delivered == []

    state["closed"] = True
    common.queue_progress(
        state,
        lambda callback: callbacks.append(callback) or True,
        lambda *args: delivered.append(args),
        item,
        2,
        2,
    )
    assert callbacks == []


class _List:
    def __init__(self):
        self.rows = []

    def GetItemCount(self):
        return len(self.rows)

    def InsertItem(self, index, value):
        self.rows.insert(index, [value] + [None] * 6)

    def SetItem(self, row, column, value):
        self.rows[row][column] = value

    def SetItemData(self, _row, _data):
        pass


def test_transfer_row_falls_back_to_size_of_the_local_payload(tmp_path, monkeypatch):
    local_file = tmp_path / "payload.bin"
    local_file.write_bytes(b"abcde")
    monkeypatch.setattr(common, "priority_label", lambda _item: "Normal")
    item = SimpleNamespace(op="upload", src=str(local_file), dst="/remote/payload.bin")
    listing = _List()
    state = {"row_seq": 0, "row_token": {}}

    common.add_row(state, listing, item, "Queued", "")

    assert listing.rows[0][3] == "5"
