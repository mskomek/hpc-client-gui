"""Display-aware geometry for the scrollable connection editor."""
from hpc_gui.services.geometry_policy import Rect


def fit_dialog_bounds(area, current, minimum, margin):
    """Return an outer window rectangle and capped minimum, in wx units."""
    width = max(1, area.width - 2 * margin)
    height = max(1, area.height - 2 * margin)
    min_w = min(max(1, minimum[0]), width)
    min_h = min(max(1, minimum[1]), height)
    w = min(max(current.width, min_w), width)
    h = min(max(current.height, min_h), height)
    x = min(max(current.x, area.x + margin), area.x + margin + width - w)
    y = min(max(current.y, area.y + margin), area.y + margin + height - h)
    return Rect(x, y, w, h), (min_w, min_h)


def footer_columns(width, button_width, gap):
    """Use as many complete action columns as fit; never shrink button text."""
    return next((n for n in (4, 2, 1) if n * button_width + (n - 1) * gap <= width), 1)


def dialog_work_area(wx, dialog, parent=None):
    """Use the owning monitor, not always the primary display."""
    for window in (parent, dialog):
        if window is not None:
            try:
                index = wx.Display.GetFromWindow(window)
                if index != wx.NOT_FOUND:
                    area = wx.Display(index).GetClientArea()
                    if area.width > 0 and area.height > 0:
                        return Rect(area.x, area.y, area.width, area.height)
            except (RuntimeError, ValueError):
                continue
    area = wx.Display(0).GetClientArea()
    return Rect(area.x, area.y, area.width, area.height)



class ConnectionDialogGeometryMixin:
    def _dip(self, value):
        return self.dlg.FromDIP(value)

    def _fit_dialog_to_display(self, *, initial=False):
        dlg = self.dlg
        area = dialog_work_area(self._wx, dlg, self.parent if initial else None)
        self._last_work_area = area
        margin = min(self._dip(12), max(0, (min(area.width, area.height) - 1) // 2))
        bounds = dlg.GetRect()
        current = Rect(bounds.x, bounds.y, bounds.width, bounds.height)
        if initial:
            current = Rect(area.x + margin, area.y + margin,
                           max(self._dip(720), self.content.GetMinSize().width + self._dip(40)),
                           self._dip(680))
        minimum = (self._dip(420), self._dip(300))
        target, minimum = fit_dialog_bounds(area, current, minimum, margin)
        dlg.SetMinSize(self._wx.Size(*minimum))
        dlg.SetMaxSize(self._wx.Size(max(1, area.width - 2 * margin), max(1, area.height - 2 * margin)))
        if initial or current != target:
            dlg.SetSize(target.x, target.y, target.width, target.height)
        self._layout_dialog_contents()

    def _layout_dialog_contents(self):
        gap = self._action_row.GetHGap()
        width = max(1, self.dlg.GetClientSize().width - 2 * self._footer_margin)
        button_width = max(button.GetBestSize().width for button in self._action_buttons)
        columns = footer_columns(width, button_width, gap)
        if self._action_row.GetCols() != columns:
            self._action_row.SetCols(columns)
        self.dlg.Layout()
        self.scrolled.Layout()
        self.scrolled.FitInside()

    def _on_dialog_size(self, event):
        event.Skip()
        if not self._destroyed:
            self._layout_dialog_contents()

    def _on_dialog_move(self, event):
        event.Skip()
        if not self._destroyed and dialog_work_area(self._wx, self.dlg) != self._last_work_area:
            self._wx.CallAfter(self._refresh_monitor_geometry)

    def _refresh_monitor_geometry(self):
        if not self._destroyed and dialog_work_area(self._wx, self.dlg) != self._last_work_area:
            self._fit_dialog_to_display()

    def _on_dialog_dpi(self, event):
        event.Skip()
        self._wx.CallAfter(self._refresh_dialog_dpi)

    def _refresh_dialog_dpi(self):
        if self._destroyed:
            return
        self._footer_margin = self._dip(12)
        self._action_row.SetHGap(self._dip(8))
        self._action_row.SetVGap(self._dip(6))
        self.dlg.GetSizer().GetItem(self._action_row).SetBorder(self._footer_margin)
        self.scrolled.SetScrollRate(self._dip(8), self._dip(8))
        self.storage_list.SetMinSize(self._wx.Size(-1, self._dip(90)))
        self._refresh_translated_controls()
        self._update_quota_status()
        self._fit_dialog_to_display()
