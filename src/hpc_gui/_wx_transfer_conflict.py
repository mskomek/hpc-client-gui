"""Native wx transfer conflict dialog and its small compatibility adapters."""

from __future__ import annotations

from pathlib import Path

from hpc_gui.services.transfer_conflict_policy import (
    ConflictFileInfo, conflict_target, destination_path, format_conflict_metadata, rename_destination,
)
from hpc_gui.core.i18n import t


_CONDITIONAL_ACTIONS = (
    "overwrite_if_newer", "overwrite_if_size_differs",
    "overwrite_if_size_differs_or_newer",
)


class _ChoiceFlag:
    """Expose the legacy checkbox API while storing scope in a wx.Choice."""

    def __init__(self, choice, index):
        self.choice, self.index = choice, index

    def GetValue(self):
        return self.choice.GetSelection() == self.index

    def SetValue(self, value):
        if value:
            self.choice.SetSelection(self.index)
        elif self.GetValue():
            self.choice.SetSelection(0)


def _supports_resume(files, item) -> bool:
    return bool(files is not None and item is not None and callable(
        getattr(files, f"resume_{item.op}", None)
    ))


def _folder(path, local):
    if local:
        return str(Path(path).parent)
    return str(destination_path("upload", path).parent)


def _middle_ellipsis(value, limit=34):
    if len(value) <= limit:
        return value
    keep = max(1, (limit - 1) // 2)
    return value[:keep] + "…" + value[-keep:]


def _comparison(source, target):
    marks = {"source": {"size": None, "time": None}, "target": {"size": None, "time": None}}
    if source.size is not None and target.size is not None:
        if source.size == target.size:
            marks["same_size"] = True
        else:
            marks["source"]["size"] = "larger" if source.size > target.size else None
            marks["target"]["size"] = "larger" if target.size > source.size else None
    if source.mtime and target.mtime:
        if source.mtime == target.mtime:
            marks["same_time"] = True
        else:
            marks["source"]["time"] = "newer" if source.mtime > target.mtime else None
            marks["target"]["time"] = "newer" if target.mtime > source.mtime else None
    return marks


def create_transfer_conflict_dialog(parent, files, item, *, metadata=None):
    """Create a comparison-first conflict dialog with stable action values."""
    try:
        import wx
    except ImportError:
        return None

    resume_supported = _supports_resume(files, item)
    source, target = metadata or (ConflictFileInfo(item.src), ConflictFileInfo(item.dst))
    partial = target.path == item.dst + ".part"
    title = t("transfer.conflict_unfinished_title") if partial else t("transfer.conflict_title")
    dlg = wx.Dialog(parent, title=title, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
    panel = wx.Panel(dlg)
    root = wx.BoxSizer(wx.VERTICAL)

    header = wx.BoxSizer(wx.HORIZONTAL)
    icon = wx.StaticBitmap(panel, bitmap=wx.ArtProvider.GetBitmap(wx.ART_WARNING, wx.ART_MESSAGE_BOX))
    header.Add(icon, 0, wx.ALIGN_TOP | wx.RIGHT, 10)
    header_text = wx.BoxSizer(wx.VERTICAL)
    basename = destination_path(item.op, target.path).name
    name = wx.StaticText(panel, label=basename)
    name.SetFont(name.GetFont().Bold())
    header_text.Add(name, 0, wx.BOTTOM, 3)
    if partial:
        display_path = str(destination_path(item.op, target.path))
        intro = t("transfer.conflict_unfinished_intro").format(path=display_path)
    else:
        target_folder = _folder(item.dst, item.op)
        intro = t("transfer.conflict_header").format(folder=_middle_ellipsis(target_folder, 42))
    intro_control = wx.StaticText(panel, label=intro)
    intro_control.SetToolTip(display_path if partial else target_folder)
    header_text.Add(intro_control, 0, wx.EXPAND)
    header.Add(header_text, 1, wx.EXPAND)
    root.Add(header, 0, wx.ALL | wx.EXPAND, 12)

    remote_source = item.op == "download"
    source_label = t("transfer.conflict_remote_source" if remote_source else "transfer.conflict_local_source")
    target_label = t("transfer.conflict_local_existing" if remote_source else "transfer.conflict_remote_existing")
    grid = wx.FlexGridSizer(rows=4, cols=3, vgap=8, hgap=12)
    grid.Add((1, 1))
    grid.Add(wx.StaticText(panel, label=source_label), 0, wx.ALIGN_CENTER_VERTICAL)
    grid.Add(wx.StaticText(panel, label=target_label), 0, wx.ALIGN_CENTER_VERTICAL)
    info_controls = {}
    marks = _comparison(source, target)
    for row, title_key in (("location", "location"), ("size", "size"), ("time", "modified")):
        grid.Add(wx.StaticText(panel, label=t(f"transfer.conflict_row_{title_key}")), 0, wx.ALIGN_CENTER_VERTICAL)
        for key, info in (("source", source), ("target", target)):
            if row == "location":
                local = (key == "source") == (item.op == "upload")
                folder = _folder(info.path, local)
                control = wx.StaticText(panel, label=_middle_ellipsis(folder), style=wx.ST_ELLIPSIZE_MIDDLE)
                control.SetToolTip(info.path)
            else:
                size, mtime = format_conflict_metadata(info)
                value = size if row == "size" else mtime
                mark = marks.get(key, {}).get("size" if row == "size" else "time")
                same = marks.get("same_size" if row == "size" else "same_time")
                control = wx.StaticText(panel, label=value)
                if mark:
                    control.SetLabel(f"{value}  ({t('transfer.conflict_tag_' + mark)})")
                    control.SetFont(control.GetFont().Bold())
                elif same:
                    control.SetLabel(f"{value}  ({t('transfer.conflict_same_size' if row == 'size' else 'transfer.conflict_same_time')})")
                    control.SetForegroundColour(wx.SystemSettings.GetColour(wx.SYS_COLOUR_GRAYTEXT))
            grid.Add(control, 0, wx.EXPAND | wx.ALIGN_CENTER_VERTICAL)
            info_controls.setdefault(key, {})[row] = control
    grid.AddGrowableCol(1, 1)
    grid.AddGrowableCol(2, 1)
    root.Add(grid, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM | wx.EXPAND, 12)

    scope = wx.BoxSizer(wx.HORIZONTAL)
    scope.Add(wx.StaticText(panel, label=t("transfer.conflict_apply_to")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
    scope_choice = wx.Choice(panel, choices=[
        t("transfer.conflict_scope_file"), t("transfer.conflict_scope_queue"),
        t("transfer.conflict_scope_session"),
    ])
    scope_choice.SetSelection(0)
    downloads_only = wx.CheckBox(panel, label=t("transfer.conflict_downloads_only"))
    downloads_only.Disable()
    scope_choice.Bind(wx.EVT_CHOICE, lambda _event: downloads_only.Enable(scope_choice.GetSelection() != 0))
    scope.Add(scope_choice, 0, wx.RIGHT, 10)
    scope.Add(downloads_only, 0, wx.ALIGN_CENTER_VERTICAL)
    root.Add(scope, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM | wx.EXPAND, 12)

    actions = wx.BoxSizer(wx.HORIZONTAL)
    cancel = wx.Button(panel, id=wx.ID_CANCEL, label=t("transfer.conflict_cancel_all"))
    actions.Add(cancel, 0, wx.RIGHT, 8)
    actions.AddStretchSpacer(1)
    overwrite = wx.Button(panel, label=t("dirs.conflict_overwrite"))
    conditional = wx.Button(panel, label=t("transfer.conflict_overwrite_menu"))
    resume_btn = wx.Button(panel, label=t("transfer.conflict_resume")) if resume_supported else None
    rename = wx.Button(panel, label=t("dirs.conflict_rename"))
    skip = wx.Button(panel, label=t("dirs.conflict_skip"))
    buttons = [overwrite, conditional] + ([resume_btn] if resume_btn else []) + [rename, skip]
    for index, button in enumerate(buttons):
        if index:
            actions.Add(button, 0, wx.LEFT, 8)
        else:
            actions.Add(button, 0)
    root.Add(actions, 0, wx.ALL | wx.EXPAND, 12)
    panel.SetSizer(root)
    outer = wx.BoxSizer(wx.VERTICAL)
    outer.Add(panel, 1, wx.EXPAND)
    dlg.SetSizer(outer)
    dlg.Fit()
    dlg.SetMinSize((520, dlg.GetSize().height))
    dlg.CenterOnParent()

    result = {"value": "cancel", "rename_target": None}

    def finish(action, modal_id=wx.ID_OK):
        result["value"] = action
        dlg.EndModal(modal_id)

    overwrite.Bind(wx.EVT_BUTTON, lambda _event: finish("overwrite"))
    skip.Bind(wx.EVT_BUTTON, lambda _event: finish("skip"))
    cancel.Bind(wx.EVT_BUTTON, lambda _event: finish("cancel", wx.ID_CANCEL))
    if resume_btn:
        resume_btn.Bind(wx.EVT_BUTTON, lambda _event: finish("resume"))

    menu = wx.Menu()
    menu_items = {}
    for action in _CONDITIONAL_ACTIONS:
        item_id = wx.NewIdRef()
        menu.Append(item_id, t(f"transfer.conflict_{action}"))
        menu_items[action] = int(item_id)
        dlg.Bind(wx.EVT_MENU, lambda _evt, value=action: finish(value), id=int(item_id))

    def choose_conditional(_event):
        conditional.PopupMenu(menu)

    conditional.Bind(wx.EVT_BUTTON, choose_conditional)

    def on_rename(_event):
        current_name = destination_path(item.op, item.dst).name
        while True:
            name_dlg = wx.TextEntryDialog(dlg, t("dirs.rename_label"), t("dirs.rename_title"), current_name)
            try:
                if name_dlg.ShowModal() != wx.ID_OK:
                    finish("cancel", wx.ID_CANCEL)
                    return
                try:
                    candidate = rename_destination(item.op, item.dst, name_dlg.GetValue().strip())
                except ValueError:
                    wx.MessageBox(t("dirs.rename_invalid"), t("login.err_title"), wx.OK | wx.ICON_ERROR)
                    continue
                try:
                    exists = conflict_target(files, item.op, candidate, include_partial=True) is not None
                except Exception:
                    finish("cancel", wx.ID_CANCEL)
                    return
                if exists:
                    wx.MessageBox(t("dirs.new_item_exists").format(path=candidate), t("login.err_title"), wx.OK | wx.ICON_ERROR)
                    continue
                finish(("rename", candidate))
                return
            finally:
                name_dlg.Destroy()

    rename.Bind(wx.EVT_BUTTON, on_rename)
    smaller_partial = (
        partial and source.size is not None and target.size is not None
        and target.size < source.size
    )
    default = resume_btn if smaller_partial and resume_btn else skip
    default.SetDefault()
    dlg.SetEscapeId(wx.ID_CANCEL)
    dlg._wx_conflict_metadata_controls = info_controls
    dlg._wx_conflict_controls = {
        "overwrite": overwrite, **menu_items,
        "skip": skip, "rename": rename,
        "cancel": cancel, "resume": resume_btn,
    }
    dlg._wx_conflict_conditional_button = conditional
    dlg._wx_conflict_scope_choice = scope_choice
    dlg._wx_conflict_menu = menu
    dlg._wx_conflict_downloads_checkbox = downloads_only
    dlg._wx_conflict_apply_all = _ChoiceFlag(scope_choice, 1)
    dlg._wx_conflict_always_use = _ChoiceFlag(scope_choice, 2)
    dlg._wx_conflict_downloads_only = downloads_only
    dlg._wx_conflict_result = result
    dlg._wx_conflict_resume_supported = resume_supported
    return dlg


__all__ = ["_supports_resume", "create_transfer_conflict_dialog"]
