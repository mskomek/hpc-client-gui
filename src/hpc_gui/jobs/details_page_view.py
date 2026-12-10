"""wxPython composition for the scrollable selected-job Details page."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from hpc_gui.core.i18n import t

_PANE_CLASSES: dict[int, Any] = {}


def _collapsible_pane(wx, parent, label: str):
    """CollapsiblePane whose label can be read back on every platform.

    wxGTK's native expander returns "" from GetLabel(), even right after
    SetLabel(); remember the last label so relabelling stays observable.
    """
    cls = _PANE_CLASSES.get(id(wx))
    if cls is None:
        class LabeledCollapsiblePane(wx.CollapsiblePane):
            def SetLabel(self, label):  # noqa: N802 - wx API
                self._hpc_label = str(label)
                super().SetLabel(label)

            def GetLabel(self):  # noqa: N802 - wx API
                return getattr(self, "_hpc_label", None) or super().GetLabel()

        cls = _PANE_CLASSES[id(wx)] = LabeledCollapsiblePane
    pane = cls(parent, label=label, style=wx.CP_DEFAULT_STYLE)
    pane._hpc_label = str(label)
    return pane


@dataclass
class DetailsPage:
    page: Any
    sizer: Any
    no_selection_panel: Any
    no_selection_label: Any
    no_selection_hint: Any
    go_to_jobs: Any
    content_panel: Any
    content_sizer: Any
    summary: Any
    values: dict[str, Any]
    labels: dict[str, Any]
    detail_label_keys: dict[str, str]
    accounting_column_keys: tuple[str, ...]
    accounting_column_labels: dict[str, str]
    warning: Any
    raw_details: Any
    accounting_box: Any
    accounting_sizer: Any
    accounting_table: Any
    refresh_accounting: Any
    raw_accounting: Any
    accounting_warning: Any
    advanced_box: Any
    advanced_sizer: Any
    toggle_accounting: Any
    toggle_advanced: Any
    state_badge: Any
    updated: Any
    progress: Any
    progress_text: Any
    pending_reason: Any
    all_fields_search: Any
    all_fields_table: Any
    refresh_details: Any
    open_output: Any
    open_folder: Any
    copy_node: Any
    action_buttons: dict[str, Any]
    script_editor_available: bool
    raw_output_box: Any
    raw_output: Any
    copy_raw_output: Any
    refresh_raw_output: Any
    section_titles: dict[str, Any]


def _button(wx, parent, label_key):
    return wx.Button(parent, label=t(label_key))


def _card(wx, parent, title_key, keys, values, labels, label_keys, section_titles):
    panel = wx.Panel(parent, style=wx.BORDER_SIMPLE)
    box = wx.BoxSizer(wx.VERTICAL)
    title = wx.StaticText(panel, label=t(title_key))
    section_titles[title_key] = title
    title.SetFont(wx.Font(wx.FontInfo(10).Bold()))
    box.Add(title, 0, wx.ALL, 6)
    for key, label_key, action in keys:
        row = wx.BoxSizer(wx.HORIZONTAL)
        label = wx.StaticText(panel, label=t(label_key))
        label.SetMinSize(wx.Size(108, -1))
        value = wx.TextCtrl(panel, style=wx.TE_READONLY | wx.BORDER_NONE)
        value.SetValue("—")
        value.SetBackgroundColour(panel.GetBackgroundColour())
        labels[key], values[key], label_keys[key] = label, value, label_key
        row.Add(label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        row.Add(value, 1, wx.EXPAND)
        if action:
            button = _button(wx, panel, f"jobs.details_action_{action}")
            button.SetName(f"details-action-{action}-{key}")
            row.Add(button, 0, wx.LEFT, 4)
        box.Add(row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)
    panel.SetSizer(box)
    return panel


def build_details_page(wx, notebook, state: dict[str, Any], kwargs: dict[str, Any] | None = None) -> DetailsPage:
    kwargs = kwargs or {}
    page = wx.ScrolledWindow(notebook, style=wx.VSCROLL)
    page.SetScrollRate(0, 16)
    root = wx.BoxSizer(wx.VERTICAL)
    no_selection = wx.Panel(page)
    empty = wx.BoxSizer(wx.VERTICAL)
    empty.AddStretchSpacer(1)
    empty_label = wx.StaticText(no_selection, label=t("jobs.no_job_selected"))
    empty_hint = wx.StaticText(no_selection, label=t("jobs.no_job_selected_hint"))
    go_to_jobs = _button(wx, no_selection, "jobs.go_to_jobs")
    for item, flags, border in ((empty_label, wx.ALIGN_CENTER | wx.BOTTOM, 6), (empty_hint, wx.ALIGN_CENTER | wx.BOTTOM, 12), (go_to_jobs, wx.ALIGN_CENTER, 0)):
        empty.Add(item, 0, flags, border)
    empty.AddStretchSpacer(1)
    no_selection.SetSizer(empty)
    root.Add(no_selection, 1, wx.EXPAND)

    content = wx.Panel(page)
    content_sizer = wx.BoxSizer(wx.VERTICAL)
    header = wx.BoxSizer(wx.HORIZONTAL)
    badge = wx.StaticText(content, label="—", style=wx.ALIGN_CENTER)
    badge.SetMinSize(wx.Size(120, -1))
    job_id = wx.TextCtrl(content, style=wx.TE_READONLY | wx.BORDER_NONE)
    job_id.SetFont(wx.Font(wx.FontInfo(11).Bold()))
    name = wx.TextCtrl(content, style=wx.TE_READONLY | wx.BORDER_NONE)
    updated = wx.StaticText(content, label="")
    for widget, proportion, flags, border in ((badge, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8), (job_id, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6), (name, 1, wx.EXPAND | wx.RIGHT, 6), (updated, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)):
        header.Add(widget, proportion, flags, border)
    refresh = _button(wx, content, "jobs.details_refresh")
    open_output = _button(wx, content, "jobs.details_open_output")
    open_folder = _button(wx, content, "jobs.details_open_folder")
    raw_details = _button(wx, content, "raw_viewer.raw_job_details")
    for widget in (refresh, open_output, open_folder, raw_details):
        header.Add(widget, 0, wx.LEFT, 4)
    content_sizer.Add(header, 0, wx.EXPAND | wx.ALL, 8)

    warning = wx.StaticText(content, label="")
    warning.Wrap(900)
    warning.Hide()
    content_sizer.Add(warning, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
    pending = wx.StaticText(content, label="")
    pending.Hide()
    content_sizer.Add(pending, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
    progress_row = wx.BoxSizer(wx.HORIZONTAL)
    progress = wx.Gauge(content, range=100)
    progress_text = wx.StaticText(content, label="")
    progress_row.Add(progress, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
    progress_row.Add(progress_text, 0, wx.ALIGN_CENTER_VERTICAL)
    content_sizer.Add(progress_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
    progress.Hide()
    progress_text.Hide()

    values, labels, label_keys, actions, section_titles = {"job_id": job_id, "name": name}, {}, {}, {}, {}
    cards = (
        ("jobs.details_overview", (("state", "jobs.details_state", ""), ("reason", "jobs.details_reason", ""), ("exit_code", "jobs.details_exit_code", ""), ("partition_qos", "jobs.details_partition_qos", ""), ("account", "jobs.details_account", ""), ("user", "jobs.details_user", ""), ("priority_restarts", "jobs.details_priority_restarts", ""), ("dependency", "jobs.details_dependency", ""))),
        ("jobs.details_time", (("submit_time", "jobs.details_submit_time", ""), ("eligible_time", "jobs.details_eligible_time", ""), ("start_time", "jobs.details_start_time", ""), ("end_time", "jobs.details_end_time", ""), ("queue_wait", "jobs.details_queue_wait", ""), ("time_limit", "jobs.details_time_limit", ""))),
        ("jobs.details_resources", (("nodes", "jobs.details_nodes", "copy_nodes"), ("batch_host", "jobs.details_batch_host", ""), ("cpus", "jobs.details_cpus", ""), ("memory", "jobs.details_memory", ""), ("gpu", "jobs.details_gpu", ""), ("requested_tres", "jobs.details_requested_tres", ""), ("allocated_tres", "jobs.details_allocated_tres", ""))),
        ("jobs.details_files", (("script_path", "jobs.details_script", "open_script"), ("workdir", "jobs.details_workdir", "open_folder"), ("stdout_path", "jobs.details_stdout", "show_output"), ("stderr_path", "jobs.details_stderr", "show_output"), ("stdin_path", "jobs.details_stdin", ""))),
    )
    grid = wx.FlexGridSizer(2, 2, 8, 8)
    grid.AddGrowableCol(0, 1)
    grid.AddGrowableCol(1, 1)
    for title, rows in cards:
        card = _card(wx, content, title, rows, values, labels, label_keys, section_titles)
        grid.Add(card, 1, wx.EXPAND)
        for action in rows:
            if action[2]:
                actions[action[0]] = next((c for c in card.GetChildren() if c.GetName() == f"details-action-{action[2]}-{action[0]}"), None)
    content_sizer.Add(grid, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
    for key, label_key in (("partition", "jobs.partition"), ("elapsed", "jobs.elapsed"), ("resources", "jobs.resources"), ("nodelist", "jobs.nodelist")):
        hidden = wx.TextCtrl(content, style=wx.TE_READONLY | wx.BORDER_NONE)
        hidden.Hide()
        values[key] = hidden
        labels[key] = wx.StaticText(content, label=t(label_key))
        labels[key].Hide()  # legacy readback only; unsized labels drew over the badge
        label_keys[key] = label_key
    values["nodes"] = values["nodes"]
    values["cpus"] = values["cpus"]

    accounting = _collapsible_pane(wx, content, t("jobs.details_accounting"))
    accounting.Collapse(True)
    accounting_inner = accounting.GetPane()
    accounting_sizer = wx.BoxSizer(wx.VERTICAL)
    accounting_toolbar = wx.BoxSizer(wx.HORIZONTAL)
    refresh_accounting = _button(wx, accounting_inner, "jobs_outputs.refresh_sacct")
    raw_accounting = _button(wx, accounting_inner, "raw_viewer.raw_accounting")
    accounting_toolbar.Add(refresh_accounting, 0, wx.RIGHT, 6)
    accounting_toolbar.Add(raw_accounting, 0)
    accounting_warning = wx.StaticText(accounting_inner, label="")
    accounting_warning.Hide()
    accounting_table = wx.ListCtrl(accounting_inner, style=wx.LC_REPORT | wx.LC_HRULES)
    column_keys = ("job_id", "state", "elapsed", "max_rss", "alloc_tres", "exit_code")
    column_labels = {"job_id":"jobs.job_id", "state":"jobs.state", "elapsed":"jobs.elapsed", "max_rss":"jobs.max_rss", "alloc_tres":"jobs.alloc_tres", "exit_code":"jobs.exit_code"}
    for index, key in enumerate(column_keys):
        accounting_table.InsertColumn(index, t(column_labels[key]))
    accounting_sizer.Add(accounting_toolbar, 0, wx.EXPAND | wx.ALL, 4)
    accounting_sizer.Add(accounting_warning, 0, wx.EXPAND | wx.ALL, 4)
    accounting_sizer.Add(accounting_table, 1, wx.EXPAND | wx.ALL, 4)
    accounting_inner.SetSizer(accounting_sizer)
    content_sizer.Add(accounting, 0, wx.EXPAND | wx.ALL, 8)

    advanced = _collapsible_pane(wx, content, t("jobs.details_all_fields"))
    advanced.Collapse(True)
    advanced_inner = advanced.GetPane()
    advanced_sizer = wx.BoxSizer(wx.VERTICAL)
    search = wx.SearchCtrl(advanced_inner, style=wx.TE_PROCESS_ENTER)
    fields_table = wx.ListCtrl(advanced_inner, style=wx.LC_REPORT | wx.LC_HRULES)
    fields_table.InsertColumn(0, t("jobs.details_field"))
    fields_table.InsertColumn(1, t("jobs.details_value"))
    fields_table.SetColumnWidth(0, 180)
    fields_table.SetColumnWidth(1, 700)
    advanced_sizer.Add(search, 0, wx.EXPAND | wx.ALL, 4)
    advanced_sizer.Add(fields_table, 1, wx.EXPAND | wx.ALL, 4)
    advanced_inner.SetSizer(advanced_sizer)
    content_sizer.Add(advanced, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

    raw_box = _collapsible_pane(wx, content, t("jobs.details_raw_output"))
    raw_box.Collapse(True)
    raw_inner = raw_box.GetPane()
    raw_sizer = wx.BoxSizer(wx.VERTICAL)
    raw_toolbar = wx.BoxSizer(wx.HORIZONTAL)
    copy_raw = _button(wx, raw_inner, "jobs.details_copy_raw_output")
    refresh_raw = _button(wx, raw_inner, "jobs.details_refresh")
    raw_toolbar.Add(copy_raw, 0, wx.RIGHT, 6)
    raw_toolbar.Add(refresh_raw, 0)
    raw_text = wx.TextCtrl(
        raw_inner,
        style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_DONTWRAP | wx.HSCROLL,
    )
    raw_text.SetFont(wx.Font(wx.FontInfo(9).Family(wx.FONTFAMILY_TELETYPE)))
    raw_sizer.Add(raw_toolbar, 0, wx.EXPAND | wx.ALL, 4)
    raw_sizer.Add(raw_text, 1, wx.EXPAND | wx.ALL, 4)
    raw_inner.SetSizer(raw_sizer)
    content_sizer.Add(raw_box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
    content.SetSizer(content_sizer)
    content.Hide()
    root.Add(content, 1, wx.EXPAND)
    page.SetSizer(root)
    page.SetVirtualSize(page.GetBestSize())

    def toggle_accounting(_event=None):
        expanded = not accounting.IsExpanded()
        accounting.Collapse(not expanded)
        state["accounting_collapsed"] = not expanded

    def toggle_advanced(_event=None):
        expanded = not advanced.IsExpanded()
        advanced.Collapse(not expanded)
        state["advanced_collapsed"] = not expanded

    search.Bind(wx.EVT_TEXT, lambda event: _filter_fields(fields_table, search.GetValue(), state.get("all_detail_fields", ())))
    def relayout(_event=None):
        content_sizer.Layout()
        page.Layout()
        page.FitInside()

    accounting.Bind(wx.EVT_COLLAPSIBLEPANE_CHANGED, lambda event: (state.update(accounting_collapsed=not accounting.IsExpanded()), relayout(event)))
    advanced.Bind(wx.EVT_COLLAPSIBLEPANE_CHANGED, lambda event: (state.update(advanced_collapsed=not advanced.IsExpanded()), relayout(event)))
    raw_box.Bind(wx.EVT_COLLAPSIBLEPANE_CHANGED, relayout)
    detail_keys = dict(label_keys)
    return DetailsPage(page, root, no_selection, empty_label, empty_hint, go_to_jobs, content, content_sizer,
                       job_id, values, labels, detail_keys, column_keys, column_labels, warning, raw_details,
                       accounting, accounting_sizer, accounting_table, refresh_accounting, raw_accounting,
                       accounting_warning, advanced, advanced_sizer, toggle_accounting, toggle_advanced,
                       badge, updated, progress, progress_text, pending, search, fields_table, refresh,
                       open_output, open_folder, actions.get("nodes"), actions,
                       callable((kwargs.get("remote_files_callbacks") or {}).get("open_script")) or callable(kwargs.get("open_script")),
                       raw_box, raw_text, copy_raw, refresh_raw, section_titles)


def _filter_fields(table, query: str, fields) -> None:
    needle = str(query or "").casefold()
    table.DeleteAllItems()
    for key, value in fields:
        if needle and needle not in f"{key} {value}".casefold():
            continue
        index = table.InsertItem(table.GetItemCount(), key)
        table.SetItem(index, 1, value)


def bind_details_actions(wx, details, notebook, controller, navigate_files, kwargs):
    """Connect the page's actions to existing workspace and detail workflows."""
    details.refresh_details.Bind(wx.EVT_BUTTON, controller.show_job_details)
    details.raw_details.Bind(wx.EVT_BUTTON, controller.open_raw_job_details)
    details.refresh_accounting.Bind(wx.EVT_BUTTON, controller.refresh_accounting)
    details.raw_accounting.Bind(wx.EVT_BUTTON, controller.open_raw_accounting)
    details.open_output.Bind(wx.EVT_BUTTON, lambda _event: notebook.SetSelection(4))
    details.open_folder.Bind(wx.EVT_BUTTON, navigate_files)
    details.refresh_raw_output.Bind(wx.EVT_BUTTON, controller.show_job_details)

    def copy_text(value):
        if wx.TheClipboard.Open():
            try:
                wx.TheClipboard.SetData(wx.TextDataObject(value))
            finally:
                wx.TheClipboard.Close()

    details.copy_raw_output.Bind(
        wx.EVT_BUTTON,
        lambda _event: copy_text(details.raw_output.GetValue()),
    )

    if details.copy_node:
        details.copy_node.Bind(wx.EVT_BUTTON, lambda _event: copy_text(details.values["nodelist"].GetValue()))
    for key, button in details.action_buttons.items():
        if key == "workdir":
            button.Bind(wx.EVT_BUTTON, navigate_files)
        elif key in {"stdout_path", "stderr_path"}:
            button.Bind(wx.EVT_BUTTON, lambda _event: notebook.SetSelection(4))
        elif key == "script_path":
            hook = kwargs.get("open_script") or (kwargs.get("remote_files_callbacks") or {}).get("open_script")
            if callable(hook):
                button.Bind(wx.EVT_BUTTON, lambda _event, cb=hook: cb(details.values["script_path"].GetValue()))
            else:
                button.SetLabel(t("raw_viewer.copy"))
                button.Bind(wx.EVT_BUTTON, lambda _event: copy_text(details.values["script_path"].GetValue()))
