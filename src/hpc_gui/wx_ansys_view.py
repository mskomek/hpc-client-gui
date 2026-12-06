"""Real wx ANSYS Trusted Tool surface wired to the framework-neutral engine."""

from __future__ import annotations

from pathlib import Path
from threading import Thread

from hpc_gui.wx_view_support import bind_owner_destroy, set_column_label
from hpc_gui.core.i18n import subscribe_language_change, t, unsubscribe_language_change
from hpc_gui.plugins.linter_tools import ToolLoadError, first_linter_tool
from hpc_gui.services.ansys_tool_presentation import AnsysToolPresentation
from hpc_gui.services.help_catalog import is_allowed_external_url
from hpc_gui.wx_ansys import FileDiagnostics, WxAnsysModel


_ALLOWED_DOC_DOMAINS = frozenset({"ansys.com", "docs.ansys.com", "ansyshelp.ansys.com"})


def _tr(key: str, fallback: str) -> str:
    val = t(key)
    return fallback if val.startswith("[") else val


def _severity_of(diag) -> str:
    sev = getattr(getattr(diag, "severity", None), "value", None)
    if isinstance(sev, str):
        return sev.lower()
    raw = getattr(diag, "severity", "")
    return str(raw).lower() if raw else "info"


def _format_location(diag) -> str:
    line = getattr(diag, "line", None)
    col = getattr(diag, "column", None)
    if line is None:
        return "?"
    return f"{line}:{col or 1}"


def build_ansys_frame(parent=None, presentation: AnsysToolPresentation | None = None, *, lifecycle=None, file_chooser=None, folder_chooser=None, browser_launcher=None, initial_documents=None):
    try:
        import wx
    except ImportError as exc:
        raise RuntimeError("wxPython is not installed") from exc

    if presentation is None:
        try:
            tool = first_linter_tool()
            presentation = AnsysToolPresentation(tool)
        except ToolLoadError as exc:
            frame = wx.Frame(parent, title=t("ansyslint.title"), size=(900, 600))
            panel = wx.Panel(frame)
            sizer = wx.BoxSizer(wx.VERTICAL)
            msg = wx.StaticText(panel, label=str(exc))
            msg.Wrap(880)
            sizer.Add(msg, 1, wx.EXPAND | wx.ALL, 12)
            close_btn = wx.Button(panel, label=t("common.close"))
            close_btn.Bind(wx.EVT_BUTTON, lambda _e: frame.Close())
            sizer.Add(close_btn, 0, wx.ALIGN_RIGHT | wx.ALL, 8)
            panel.SetSizer(sizer)
            frame.Show()
            return frame

    model = WxAnsysModel(presentation)
    frame = wx.Frame(parent, title=f"{t('ansyslint.title')} — {presentation.tool.title}", size=(1000, 700))
    panel = wx.Panel(frame)
    root = wx.BoxSizer(wx.VERTICAL)

    # Toolbar: file / folder pick + lint
    toolbar = wx.BoxSizer(wx.HORIZONTAL)
    pick_files_btn = wx.Button(panel, label=_tr("ansyslint.pick_files", "Pick Files"))
    pick_folder_btn = wx.Button(panel, label=_tr("ansyslint.pick_folder", "Pick Folder"))
    lint_btn = wx.Button(panel, label=_tr("ansyslint.lint", "Lint"))
    clear_btn = wx.Button(panel, label=_tr("ansyslint.clear", "Clear"))
    # Use translated labels where available; fallback to English
    toolbar.Add(pick_files_btn, 0, wx.RIGHT, 6)
    toolbar.Add(pick_folder_btn, 0, wx.RIGHT, 6)
    toolbar.Add(lint_btn, 0, wx.RIGHT, 6)
    toolbar.AddStretchSpacer(1)
    toolbar.Add(clear_btn, 0, wx.LEFT, 6)
    root.Add(toolbar, 0, wx.EXPAND | wx.ALL, 8)

    # Status / summary
    _summary_tpl = _tr("ansyslint.summary_label", "{e} error(s), {w} warning(s), {i} info")
    summary_label = wx.StaticText(panel, label=_summary_tpl.replace("{e}", "0").replace("{w}", "0").replace("{i}", "0"))
    root.Add(summary_label, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)

    splitter = wx.SplitterWindow(panel)
    top_panel = wx.Panel(splitter)
    bottom_panel = wx.Panel(splitter)
    # Results list - parent must be top_panel for sizer correctness
    results_ctrl = wx.ListCtrl(top_panel, style=wx.LC_REPORT | wx.LC_SINGLE_SEL)
    results_ctrl.InsertColumn(0, _tr("ansyslint.col_file", "File"))
    results_ctrl.InsertColumn(1, _tr("ansyslint.col_severity", "Severity"))
    results_ctrl.InsertColumn(2, _tr("ansyslint.col_location", "Location"))
    results_ctrl.InsertColumn(3, _tr("ansyslint.col_code", "Code"))
    results_ctrl.InsertColumn(4, _tr("ansyslint.col_message", "Message"))
    top_sizer = wx.BoxSizer(wx.VERTICAL)
    top_sizer.Add(results_ctrl, 1, wx.EXPAND | wx.ALL, 4)
    top_panel.SetSizer(top_sizer)
    # detail area - parent bottom_panel
    detail = wx.TextCtrl(bottom_panel, style=wx.TE_MULTILINE | wx.TE_READONLY)
    detail.SetMinSize(wx.Size(-1, 140))
    copy_diag_btn = wx.Button(bottom_panel, label=t("ansyslint.copy_diagnostic"))
    copy_fix_btn = wx.Button(bottom_panel, label=t("ansyslint.copy_suggestion"))
    open_doc_btn = wx.Button(bottom_panel, label=t("ansyslint.open_documentation"))
    detail_bar = wx.BoxSizer(wx.HORIZONTAL)
    detail_bar.Add(copy_diag_btn, 0, wx.RIGHT, 6)
    detail_bar.Add(copy_fix_btn, 0, wx.RIGHT, 6)
    detail_bar.Add(open_doc_btn, 0, wx.RIGHT, 6)
    detail_bar.AddStretchSpacer(1)
    bottom_sizer = wx.BoxSizer(wx.VERTICAL)
    bottom_sizer.Add(detail, 1, wx.EXPAND | wx.ALL, 4)
    bottom_sizer.Add(detail_bar, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)
    bottom_panel.SetSizer(bottom_sizer)
    splitter.SplitHorizontally(top_panel, bottom_panel, 380)
    splitter.SetMinimumPaneSize(120)
    root.Add(splitter, 1, wx.EXPAND | wx.ALL, 8)

    panel.SetSizer(root)

    state = {"results": (), "rows": (), "selected_diag": None, "totals": {"error": 0, "warning": 0, "info": 0}, "closed": False, "generation": 0}

    def refresh_labels(_lang=None):
        if state["closed"]:
            return
        frame.SetTitle(f"{t('ansyslint.title')} — {presentation.tool.title}")
        copy_diag_btn.SetLabel(t("ansyslint.copy_diagnostic"))
        copy_fix_btn.SetLabel(t("ansyslint.copy_suggestion"))
        open_doc_btn.SetLabel(t("ansyslint.open_documentation"))
        pick_files_btn.SetLabel(_tr("ansyslint.pick_files", "Pick Files"))
        pick_folder_btn.SetLabel(_tr("ansyslint.pick_folder", "Pick Folder"))
        lint_btn.SetLabel(_tr("ansyslint.lint", "Lint"))
        clear_btn.SetLabel(_tr("ansyslint.clear", "Clear"))
        try:
            set_column_label(results_ctrl, 0, _tr("ansyslint.col_file", "File"))
            set_column_label(results_ctrl, 1, _tr("ansyslint.col_severity", "Severity"))
            set_column_label(results_ctrl, 2, _tr("ansyslint.col_location", "Location"))
            set_column_label(results_ctrl, 3, _tr("ansyslint.col_code", "Code"))
            set_column_label(results_ctrl, 4, _tr("ansyslint.col_message", "Message"))
        except Exception:
            pass
        refresh_result_text()
        frame.Layout()

    def refresh_result_text():
        totals = state["totals"]
        summary_label.SetLabel(t("ansyslint.summary_label").format(e=totals["error"], w=totals["warning"], i=totals["info"]))
        for index, row in enumerate(state["rows"]):
            if row[5] is None and row[3] == "-":
                results_ctrl.SetItem(index, 4, t("ansyslint.no_findings"))
        selected = results_ctrl.GetFirstSelected()
        if selected >= 0:
            show_selected_row(selected)
        elif not state["rows"] and detail.GetValue():
            detail.SetValue(t("ansyslint.no_findings"))

    def render_results(results: tuple[FileDiagnostics, ...]):
        state["results"] = results
        state["selected_diag"] = None
        results_ctrl.DeleteAllItems()
        totals = {"error": 0, "warning": 0, "info": 0}
        # Grouped display: one row per diagnostic, sorted by file then severity
        rows = []
        for fd in results:
            if fd.state.status == "failed":
                rows.append((fd.path, "error", "?", "ENGINE", fd.state.error or "engine failed", None))
                totals["error"] += 1
                continue
            diags = fd.state.diagnostics or ()
            if not diags:
                rows.append((fd.path, "info", "-", "-", t("ansyslint.no_findings"), None))
                continue
            for d in diags:
                sev = _severity_of(d)
                if sev not in totals:
                    sev = "info"
                totals[sev] += 1
                rows.append((fd.path, sev, _format_location(d), getattr(d, "code", ""), getattr(d, "message", str(d)), d))
        state["rows"] = tuple(sorted(rows, key=lambda x: (x[0], {"error": 0, "warning": 1, "info": 2}.get(x[1], 9))))
        for r in state["rows"]:
            idx = results_ctrl.InsertItem(results_ctrl.GetItemCount(), r[0])
            results_ctrl.SetItem(idx, 1, r[1])
            results_ctrl.SetItem(idx, 2, r[2])
            results_ctrl.SetItem(idx, 3, r[3])
            results_ctrl.SetItem(idx, 4, r[4])
        # resize cols
        for col, w in enumerate((280, 80, 80, 120, 420)):
            try:
                results_ctrl.SetColumnWidth(col, w)
            except Exception:
                pass
        state["totals"] = totals
        refresh_result_text()
        if not rows:
            detail.SetValue(_tr("ansyslint.no_findings", "no findings"))
        elif len(results) == 0:
            detail.SetValue(_tr("ansyslint.no_supported_files", "No supported files to lint."))
        else:
            detail.SetValue("")

    def show_error(msg: str):
        import wx as _wx
        _wx.MessageBox(msg, t("ansyslint.title"), _wx.OK | _wx.ICON_ERROR)

    def do_lint_files(paths: list[str]):
        if state["closed"]:
            return
        if not paths:
            show_error(_tr("ansyslint.no_file_selected", "No file selected"))
            return
        state["generation"] += 1
        generation = state["generation"]
        paths = tuple(paths)

        def worker():
            try:
                valid = []
                for p in paths:
                    pp = Path(p)
                    if not pp.is_file():
                        raise ValueError(_tr("ansyslint.invalid_file", "Invalid file: {path}").format(path=p))
                    text = pp.read_text(encoding="utf-8")
                    valid.append((str(pp), text))
                results = model.lint_files(valid)
                import wx as _wx
                def _cb():
                    if state["closed"] or generation != state["generation"]:
                        return
                    render_results(results)
                    if not results:
                        show_error(_tr("ansyslint.no_supported_files", "No supported files to lint."))
                _wx.CallAfter(_cb)
            except Exception as exc:
                import wx as _wx
                _wx.CallAfter(lambda e=exc: show_error(f"{type(e).__name__}: {e}") if not state["closed"] and generation == state["generation"] else None)
        Thread(target=worker, daemon=True).start()

    def lint_snapshots(documents):
        if state["closed"]:
            return
        state["generation"] += 1
        generation = state["generation"]
        snapshots = tuple(documents)

        def worker():
            try:
                results = model.lint_files(snapshots)
                def done():
                    if not state["closed"] and generation == state["generation"]:
                        render_results(results)
                wx.CallAfter(done)
            except Exception as exc:
                wx.CallAfter(lambda e=exc: show_error(str(e))
                             if not state["closed"] and generation == state["generation"] else None)

        Thread(target=worker, daemon=True).start()

    def do_lint_folder(folder: str):
        if state["closed"]:
            return
        state["generation"] += 1
        generation = state["generation"]
        pp = Path(folder)
        if not pp.is_dir():
            show_error(_tr("ansyslint.invalid_folder", "Invalid folder: {path}").format(path=folder))
            return
        def worker():
            try:
                results = model.lint_folder(str(pp), lambda p: Path(p).read_text(encoding="utf-8"))
                import wx as _wx
                def _cb():
                    if state["closed"] or generation != state["generation"]:
                        return
                    render_results(results)
                    if not results:
                        show_error(_tr("ansyslint.no_supported_files", "No supported files to lint."))
                _wx.CallAfter(_cb)
            except Exception as exc:
                import wx as _wx
                _wx.CallAfter(lambda e=exc: show_error(f"{type(e).__name__}: {e}") if not state["closed"] and generation == state["generation"] else None)
        Thread(target=worker, daemon=True).start()

    def on_pick_files(_evt):
        if file_chooser is not None:
            try:
                paths = file_chooser()
                if paths is not None:
                    do_lint_files(list(paths))
            except Exception as exc:
                show_error(str(exc))
            return
        import wx as _wx
        suffixes = presentation.view.suffixes or frozenset({".wbjn", ".jou", ".ccl", ".ansys"})
        wild = ";".join(f"*{s}" for s in sorted(suffixes)) if suffixes else "*.*"
        dlg = _wx.FileDialog(frame, _tr("ansyslint.pick_files", "Pick Files"), wildcard=f"Supported ({wild})|{wild}|All files (*.*)|*.*", style=_wx.FD_OPEN | _wx.FD_MULTIPLE)
        try:
            if dlg.ShowModal() == _wx.ID_OK:
                do_lint_files(list(dlg.GetPaths()))
        finally:
            dlg.Destroy()

    def on_pick_folder(_evt):
        if folder_chooser is not None:
            try:
                folder = folder_chooser()
                if folder:
                    do_lint_folder(str(folder))
            except Exception as exc:
                show_error(str(exc))
            return
        import wx as _wx
        dlg = _wx.DirDialog(frame, _tr("ansyslint.pick_folder", "Pick Folder"))
        try:
            if dlg.ShowModal() == _wx.ID_OK:
                do_lint_folder(dlg.GetPath())
        finally:
            dlg.Destroy()

    def on_lint(_evt):
        # if no selection, prompt for files
        on_pick_files(_evt)

    def on_clear(_evt):
        state["generation"] += 1
        render_results(())

    def on_select(evt):
        show_selected_row(evt.GetIndex())

    def show_selected_row(idx):
        # find diagnostic for detail
        # iterate rows as rendered
        if idx < 0 or idx >= results_ctrl.GetItemCount():
            return
        if idx >= len(state["rows"]):
            return
        row = state["rows"][idx]
        diag = row[5]
        state["selected_diag"] = diag
        if diag is None:
            detail.SetValue(f"{row[0]}: {results_ctrl.GetItemText(idx, 4)}")
            return
        from hpc_gui.services.lint_result_format import format_diagnostic_explanation

        detail.SetValue("\n".join(format_diagnostic_explanation(diag)))

    def on_copy_diag(_evt):
        import wx as _wx
        d = state["selected_diag"]
        if d is None:
            # copy all visible rows
            txt = "\n".join(f"{results_ctrl.GetItemText(r, 0)} [{results_ctrl.GetItemText(r,1)} {results_ctrl.GetItemText(r,2)}] {results_ctrl.GetItemText(r,3)}: {results_ctrl.GetItemText(r,4)}" for r in range(results_ctrl.GetItemCount()))
            if _wx.TheClipboard.Open():
                _wx.TheClipboard.SetData(_wx.TextDataObject(txt))
                _wx.TheClipboard.Close()
            return
        expl = getattr(d, "explanation", "") or getattr(d, "message", "")
        txt = f"{_tr('ansyslint.why_flagged', 'why flagged')}: {expl}\n{_tr('ansyslint.confidence', 'confidence')}: {'heuristic' if getattr(d, 'is_heuristic', False) else 'structural'}"
        if _wx.TheClipboard.Open():
            _wx.TheClipboard.SetData(_wx.TextDataObject(txt))
            _wx.TheClipboard.Close()

    def on_copy_fix(_evt):
        import wx as _wx
        d = state["selected_diag"]
        fix = getattr(d, "suggested_fix", "") if d else ""
        if not fix:
            return
        if _wx.TheClipboard.Open():
            _wx.TheClipboard.SetData(_wx.TextDataObject(str(fix)))
            _wx.TheClipboard.Close()

    def on_open_doc(_evt):
        import wx as _wx
        d = state["selected_diag"]
        url = getattr(d, "source_url", "") if d else ""
        if not url:
            show_error("No documentation URL for selected diagnostic.")
            return
        if not is_allowed_external_url(url, set(_ALLOWED_DOC_DOMAINS)):
            show_error(f"URL not allowed: {url}")
            return
        launcher = browser_launcher or _wx.LaunchDefaultBrowser
        try:
            launcher(url)
        except Exception as exc:
            show_error(str(exc))

    pick_files_btn.Bind(wx.EVT_BUTTON, on_pick_files)
    pick_folder_btn.Bind(wx.EVT_BUTTON, on_pick_folder)
    lint_btn.Bind(wx.EVT_BUTTON, on_lint)
    clear_btn.Bind(wx.EVT_BUTTON, on_clear)
    results_ctrl.Bind(wx.EVT_LIST_ITEM_SELECTED, on_select)
    copy_diag_btn.Bind(wx.EVT_BUTTON, on_copy_diag)
    copy_fix_btn.Bind(wx.EVT_BUTTON, on_copy_fix)
    open_doc_btn.Bind(wx.EVT_BUTTON, on_open_doc)

    def on_close(evt):
        if state["closed"]:
            evt.Skip()
            return
        state["closed"] = True
        unsubscribe_language_change(refresh_labels)
        evt.Skip()

    frame.Bind(wx.EVT_CLOSE, on_close)

    def dispose_owner():
        state["closed"] = True
        unsubscribe_language_change(refresh_labels)

    bind_owner_destroy(wx, frame, dispose_owner)
    subscribe_language_change(refresh_labels)
    if lifecycle is not None:
        lifecycle.register_cleanup(lambda: frame.Close() if not state["closed"] else None)
    frame._wx_ansys_controls = {
        "pick_files": pick_files_btn,
        "pick_folder": pick_folder_btn,
        "lint": lint_btn,
        "clear": clear_btn,
        "results": results_ctrl,
        "detail": detail,
        "copy_diag": copy_diag_btn,
        "copy_fix": copy_fix_btn,
        "open_doc": open_doc_btn,
        "summary": summary_label,
    }
    frame._wx_ansys_model = model
    frame._wx_ansys_render = render_results
    frame._wx_ansys_do_lint_files = do_lint_files
    frame._wx_ansys_do_lint_folder = do_lint_folder
    frame._wx_ansys_lint_snapshots = lint_snapshots
    refresh_labels()
    frame.Show()
    if initial_documents is not None:
        lint_snapshots(initial_documents)
    return frame


def show_ansys_lint(parent=None, presentation: AnsysToolPresentation | None = None, *, lifecycle=None, file_chooser=None, folder_chooser=None, browser_launcher=None, initial_documents=None):
    return build_ansys_frame(parent, presentation, lifecycle=lifecycle, file_chooser=file_chooser, folder_chooser=folder_chooser, browser_launcher=browser_launcher, initial_documents=initial_documents)


__all__ = ["build_ansys_frame", "show_ansys_lint"]
