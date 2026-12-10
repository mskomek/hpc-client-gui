from __future__ import annotations

import time
from pathlib import Path

import pytest

from hpc_gui.wx_logs import WxLogsModel, group_repeated_ssh_commands


def _record(second: int, message: str, *, level: str = "INFO") -> str:
    hour, minute = divmod((12 * 60 + second // 60) % (24 * 60), 60)
    second = second % 60
    return (
        f"2026-10-21 {hour:02d}:{minute:02d}:{second:02d} | {level} | "
        f"hpc_gui.ssh.client | {message}\n"
    )


def _query(second: int, command: str, duration: float = 0.13) -> str:
    return _record(second, f"SSH$ {command}") + _record(
        second, f"[exit=0 duration={duration:.2f}s]"
    )


def _groups(text: str):
    return [entry for entry in group_repeated_ssh_commands(text) if entry.is_group]


def test_interleaved_polling_families_stay_in_one_group_with_distinct_counts():
    text = "".join(
        (
            _query(1, "squeue -h -u alice -o %i", 0.13),
            _query(2, "scontrol show job 1001", 0.15),
            _query(3, "squeue -h -u alice -o %i", 0.14),
            _query(4, "sacct -n -j 1001", 0.20),
            _query(5, "sstat --jobs=1001", 0.16),
            _query(6, "lssrv", 0.18),
        )
    )

    entries = group_repeated_ssh_commands(text)

    assert len(entries) == 1
    group = entries[0]
    assert group.command_count == 6
    assert group.family_counts == (
        ("squeue", 2),
        ("scontrol", 1),
        ("sacct", 1),
        ("sstat", 1),
        ("lssrv", 1),
    )
    assert [(item.command, item.count) for item in group.polling_commands] == [
        ("squeue -h -u alice -o %i", 2),
        ("scontrol show job 1001", 1),
        ("sacct -n -j 1001", 1),
        ("sstat --jobs=1001", 1),
        ("lssrv", 1),
    ]
    assert group.polling_commands[0].min_duration == 0.13
    assert group.polling_commands[0].max_duration == 0.14
    assert group.polling_commands[0].last_timestamp == "2026-10-21 12:00:03"
    assert "".join(group.raw_lines) == text


@pytest.mark.parametrize(
    "interruption",
    [
        _record(3, "ordinary message"),
        _record(3, "WARNING: scheduler is slow"),
        _record(3, "authentication failed", level="ERROR"),
        _record(3, "[exit=2 duration=0.20s]"),
        _record(3, "[timeout after 1.0s exit=124]"),
        _record(3, "STDERR: permission denied"),
    ],
    ids=["ordinary", "warning", "error", "nonzero", "timeout", "stderr"],
)
def test_interruption_breaks_polling_run_and_remains_visible(interruption: str):
    before = _query(1, "squeue -h") + _query(2, "sacct -n -P")
    after = _query(4, "scontrol show job 42") + _query(5, "sinfo -h")
    text = before + interruption + after

    entries = group_repeated_ssh_commands(text)

    assert [(entry.command_count, entry.first_timestamp) for entry in _groups(text)] == [
        (2, "2026-10-21 12:00:01"),
        (2, "2026-10-21 12:00:04"),
    ]
    assert "".join(line for entry in entries for line in entry.raw_lines) == text
    if "WARNING" in interruption or "ERROR" in interruption or "STDERR" in interruption:
        assert sum(interruption.strip() in line for entry in entries for line in entry.raw_lines) == 1


def test_identical_plain_lines_collapse_but_keep_all_raw_text():
    line1 = _record(1, "plugin refresh complete")
    line2 = _record(2, "plugin refresh complete")

    entries = group_repeated_ssh_commands(line1 + line2)

    assert len(entries) == 1
    assert entries[0].repeat_count == 2
    assert entries[0].raw_lines == (line1, line2)


def test_copy_and_export_keep_full_raw_log(tmp_path: Path):
    raw = _query(1, "squeue -h") + _query(2, "squeue -h")
    path = tmp_path / "app.log"
    path.write_text(raw, encoding="utf-8")
    exported = []
    model = WxLogsModel(
        path,
        bundle=lambda destination: exported.append(path.read_text(encoding="utf-8"))
        or Path(destination) / "bundle.zip",
    )

    model.refresh()

    assert model.copy_all() == raw
    assert model.copy_selection(0, len(raw)) == raw
    assert model.export_bundle(str(tmp_path)) == tmp_path / "bundle.zip"
    assert exported == [raw]


@pytest.fixture
def wx_app():
    wx = pytest.importorskip("wx")
    app = wx.App.Get() or wx.App(False)
    existing = set(wx.GetTopLevelWindows())
    yield app
    for window in set(wx.GetTopLevelWindows()) - existing:
        try:
            window.Destroy()
        except Exception:
            pass
    try:
        app.ProcessPendingEvents()
        wx.SafeYield()
    except Exception:
        pass


def _pump_until(predicate, timeout_s: float = 5.0) -> bool:
    wx = pytest.importorskip("wx")
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        wx.Yield()
        if predicate():
            return True
        time.sleep(0.01)
    return bool(predicate())


def _toggle_checkbox(wx, checkbox) -> None:
    checkbox.SetValue(not checkbox.GetValue())
    event = wx.CommandEvent(wx.EVT_CHECKBOX.evtType[0], checkbox.GetId())
    checkbox.GetEventHandler().ProcessEvent(event)


@pytest.mark.gui
@pytest.mark.wx
def test_distinct_command_expansion_is_lazy_and_refresh_keeps_state(
    tmp_path: Path, wx_app, monkeypatch
):
    wx = pytest.importorskip("wx")
    from hpc_gui.core import i18n
    from hpc_gui.core.i18n import current_language, load_language
    from hpc_gui.wx_logs_view import build_logs_panel

    previous_language = current_language()
    load_language("en")
    monkeypatch.setattr(i18n, "app_data_dir", lambda: tmp_path)
    path = tmp_path / "app.log"
    initial = _query(1, "squeue -h") + _query(2, "squeue -h")
    path.write_text(initial, encoding="utf-8")
    parent = wx.Frame(None, title="logs-lazy-test", size=(900, 600))
    host = build_logs_panel(parent, model=WxLogsModel(path))
    parent.Show()
    host.Show()
    controls = host._wx_logs_controls
    assert _pump_until(lambda: host._wx_logs_model.text == initial)
    _toggle_checkbox(wx, controls["collapse_repeats"])
    tree = controls["grouped"]
    root = tree.GetRootItem()
    group, _cookie = tree.GetFirstChild(root)
    command, _cookie = tree.GetFirstChild(group)
    assert tree.GetChildrenCount(group, False) == 1
    assert tree.GetChildrenCount(command, False) == 1
    assert tree.GetItemText(tree.GetFirstChild(command)[0]) == "Expand to view raw lines"

    tree.Expand(group)
    tree.Expand(command)
    assert tree.GetChildrenCount(command, False) == 4
    appended = _query(3, "squeue -h") + _query(4, "squeue -h")
    with path.open("a", encoding="utf-8") as stream:
        stream.write(appended)
    host._wx_logs_refresh()
    expected = initial + appended
    assert _pump_until(lambda: host._wx_logs_model.text == expected)
    def first_command():
        group, _cookie = tree.GetFirstChild(tree.GetRootItem())
        if not group.IsOk():
            return group, group
        command, _cookie = tree.GetFirstChild(group)
        return group, command

    def rerendered():
        _group, command = first_command()
        return command.IsOk() and tree.GetChildrenCount(command, False) == 8

    # The tree re-render can land on a later event-loop turn than the model
    # text update (seen under GTK); wait for it instead of racing it.
    assert _pump_until(rerendered)
    group, command = first_command()
    assert tree.IsExpanded(group) and tree.IsExpanded(command)
    assert tree.GetChildrenCount(group, False) == 1
    assert tree.GetChildrenCount(command, False) == 8
    host.Destroy()
    parent.Destroy()
    load_language(previous_language)


@pytest.mark.gui
@pytest.mark.wx
@pytest.mark.performance
def test_20k_line_polling_render_eagerly_creates_only_distinct_commands(
    tmp_path: Path, wx_app, monkeypatch
):
    wx = pytest.importorskip("wx")
    from hpc_gui.core import i18n
    from hpc_gui.core.i18n import current_language, load_language
    from hpc_gui.wx_logs_view import build_logs_panel

    previous_language = current_language()
    load_language("en")
    monkeypatch.setattr(i18n, "app_data_dir", lambda: tmp_path)
    commands = ("squeue -h", "scontrol show job 42", "sacct -n -j 42")
    raw = "".join(_query(index, commands[index % len(commands)]) for index in range(10_000))
    path = tmp_path / "large.log"
    path.write_text(raw, encoding="utf-8")
    model = WxLogsModel(path)
    model.text = raw
    model.refresh = lambda: raw
    parent = wx.Frame(None, title="logs-20k-test", size=(900, 600))
    host = build_logs_panel(parent, model=model)
    parent.Show()
    host.Show()
    started = time.monotonic()
    _toggle_checkbox(wx, host._wx_logs_controls["collapse_repeats"])
    elapsed = time.monotonic() - started
    tree = host._wx_logs_controls["grouped"]
    group, _cookie = tree.GetFirstChild(tree.GetRootItem())
    assert elapsed < 8.0
    assert tree.GetChildrenCount(tree.GetRootItem(), False) == 1
    assert tree.GetChildrenCount(group, False) == 3
    child, cookie = tree.GetFirstChild(group)
    while child.IsOk():
        assert tree.GetChildrenCount(child, False) == 1
        child, cookie = tree.GetNextChild(group, cookie)
    host.Destroy()
    parent.Destroy()
    load_language(previous_language)


def test_redacted_user_placeholder_is_not_a_shell_redirect():
    # Real logs redact the user name as ``<user>``; it must still group.
    from hpc_gui.wx_logs import group_repeated_ssh_commands

    pair = (
        '2026-12-07 12:53:{s:02d} | INFO | hpc_gui.ssh | SSH$ squeue -h -u <user> -o "%i|%P|%j"\n'
        "2026-12-07 12:53:{s:02d} | INFO | hpc_gui.ssh | [exit=0 duration=0.13s]\n"
    )
    entries = group_repeated_ssh_commands("".join(pair.format(s=s) for s in range(5)))
    assert len(entries) == 1
    assert entries[0].is_group and entries[0].command_count == 5
