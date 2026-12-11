"""Details fields must render their values and keep collapsible headers.

On Windows, ``wx.HSCROLL`` on a single-line ``TextCtrl`` adds a horizontal
scroll bar that fills the whole 18 px field, so a correctly filled field showed
only the scroll-bar thumb (which looks like "—"). ``StaticBoxSizer.ShowItems``
also hid the "Accounting details" / "Advanced" boxes, so their headers vanished
and the sections could never be expanded.
"""

import pytest

wx = pytest.importorskip("wx")

from hpc_gui.wx_jobs import build_jobs_panel


def _build_panel():
    app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    panel = build_jobs_panel(
        frame,
        list_jobs=lambda: [],
        read_output=lambda _job: {"stdout": "", "stderr": ""},
    )
    frame.Show()
    wx.Yield()
    return app, frame, panel


def _close(frame):
    try:
        frame.Destroy()
    except Exception:
        pass
    wx.Yield()


@pytest.mark.gui
@pytest.mark.wx
def test_single_line_detail_fields_have_no_horizontal_scrollbar():
    _app, frame, panel = _build_panel()
    try:
        values = panel._wx_jobs_controls["detail_values"]
        assert {"job_id", "workdir", "stdout_path", "reason"} <= set(values)
        for key, control in values.items():
            assert not control.IsMultiLine(), key
            assert not control.GetWindowStyleFlag() & wx.HSCROLL, key
    finally:
        _close(frame)


@pytest.mark.gui
@pytest.mark.wx
def test_collapsible_panes_keep_their_headers_and_content_state():
    _app, frame, panel = _build_panel()
    try:
        ctrls = panel._wx_jobs_controls
        state = panel._wx_jobs_state
        accounting_box, advanced_box = ctrls["accounting_box"], ctrls["advanced_box"]
        reason = ctrls["detail_values"]["reason"]
        assert state["accounting_collapsed"] and state["advanced_collapsed"]
        assert accounting_box.IsShown() and advanced_box.IsShown()
        # Reason moved into the always-visible Overview card in the redesign.
        assert reason.IsShown()
        assert not accounting_box.IsExpanded()

        ctrls["collapse_advanced"]()
        ctrls["collapse_accounting"]()
        assert reason.IsShown() and accounting_box.IsExpanded()

        ctrls["collapse_advanced"]()
        ctrls["collapse_accounting"]()
        assert reason.IsShown() and not accounting_box.IsExpanded()
        assert accounting_box.IsShown() and advanced_box.IsShown()
    finally:
        _close(frame)


@pytest.mark.gui
@pytest.mark.wx
def test_no_stray_labels_or_missing_translation_keys_on_details_page():
    _app, frame, panel = _build_panel()
    try:
        ctrls = panel._wx_jobs_controls
        labels = ctrls["detail_labels"]
        # Legacy readback-only fields have no place in the layout; a shown
        # label drew "NodeLists" over the state badge.
        for key in ("partition", "elapsed", "resources", "nodelist"):
            assert not labels[key].IsShown(), key
        page = ctrls["details_page"]
        pending = [page]
        while pending:
            window = pending.pop()
            pending.extend(window.GetChildren())
            label = window.GetLabel() if hasattr(window, "GetLabel") else ""
            assert not (label.startswith("[") and label.endswith("]")), label
    finally:
        _close(frame)
