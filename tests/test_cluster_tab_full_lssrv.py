from pathlib import Path

import pytest

from hpc_gui.core import i18n
from hpc_gui.services.ansi_text import strip_ansi
from hpc_gui.services.parser_registry import parse


FIXTURE = Path(__file__).parent / "fixtures" / "lssrv_truba_ansi.txt"


@pytest.mark.parametrize("raw", [FIXTURE.read_text(encoding="utf-8"), strip_ansi(FIXTURE.read_text(encoding="utf-8"))])
def test_lssrv_parses_all_fields_and_update_time(raw):
    result = parse("truba.lssrv.v1", raw)
    assert result.ok
    assert len(result.data) == 7
    debug = next(row for row in result.data if row.partition == "debug")
    assert (
        debug.free_cpus, debug.total_cpus, debug.wait_jobs_resources,
        debug.wait_jobs_total, debug.nodes_total, debug.max_job_time,
        debug.min_nodes_per_job, debug.max_nodes_per_job,
        debug.cores_per_node, debug.memory_mb_per_core,
    ) == ("342", "22152", "1", "321", "257", "4:00:00", "1", "infinite", "40+", "4788")
    assert debug.last_update == "10 DEC 26 15:15 +03"


@pytest.fixture
def english_ui(monkeypatch, tmp_path):
    old_language = i18n.current_language()
    monkeypatch.setattr(i18n, "app_data_dir", lambda: tmp_path)
    i18n.set_language("en")
    yield
    i18n.set_language(old_language)


@pytest.mark.gui
@pytest.mark.wx
def test_cluster_tab_renders_all_fixture_columns(english_ui):
    wx = pytest.importorskip("wx")
    from support.wx_jobs_test_harness import build_workspace, click_button, close_frame, pump_wx

    app, frame, panel = build_workspace(
        has_status_capability=lambda: True,
        refresh_lssrv=lambda: FIXTURE.read_text(encoding="utf-8"),
    )
    try:
        controls = panel._wx_jobs_controls
        click_button(controls["btn_refresh_lssrv"])
        table = controls["cluster_servers_table"]
        assert pump_wx(lambda: table.GetItemCount() == 7)
        assert table.GetColumnCount() == 12
        assert [table.GetItemText(3, col) for col in range(12)] == [
            "debug", "342", "22152", "98.5", "1", "321", "257",
            "4:00:00", "1", "infinite", "40+", "4788",
        ]
        assert controls["cluster_last_update"].GetLabel() == "Last update: 10 DEC 26 15:15 +03"
    finally:
        close_frame(frame)


@pytest.mark.gui
@pytest.mark.wx
def test_raw_viewer_styles_ansi_copies_plain_text_and_localizes_unknown_exit(english_ui, monkeypatch):
    wx = pytest.importorskip("wx")
    from hpc_gui.services.raw_command_result import RawCommandResult
    from hpc_gui.wx_raw_viewer import show_raw_viewer

    app = wx.App.Get() or wx.App(False)
    parent = wx.Frame(None)
    raw = RawCommandResult.from_response(
        source_id="lssrv", command="lssrv", stdout="\x1b[93;100;1mGOLD\x1b[0m plain", exit_code=-1,
    )
    copied = []

    class Clipboard:
        def Open(self):
            return True

        def SetData(self, data):
            copied.append(data.GetText())
            return True

        def Close(self):
            return None

    monkeypatch.setattr(wx, "TheClipboard", Clipboard())

    def inspect_dialog(dialog):
        controls = dialog.GetChildren()
        output = next(c for c in controls if isinstance(c, wx.TextCtrl) and "GOLD" in c.GetValue())
        assert output.GetValue() == "GOLD plain"
        attr = wx.TextAttr()
        assert output.GetStyle(0, attr)
        assert attr.GetTextColour().GetAsString(wx.C2S_HTML_SYNTAX).lower() == "#ffff55"
        assert attr.GetBackgroundColour().GetAsString(wx.C2S_HTML_SYNTAX).lower() == "#555555"
        assert any(isinstance(c, wx.StaticText) and c.GetLabel() == "Exit code: not reported" for c in controls)
        copy_button = next(c for c in controls if isinstance(c, wx.Button) and c.GetLabel() == "Copy")
        copy_button.GetEventHandler().ProcessEvent(wx.CommandEvent(wx.wxEVT_BUTTON, copy_button.GetId()))
        assert copied == ["GOLD plain"]
        return wx.ID_CLOSE

    monkeypatch.setattr(wx.Dialog, "ShowModal", inspect_dialog)
    try:
        show_raw_viewer(parent, raw)
    finally:
        parent.Destroy()
        wx.Yield()
