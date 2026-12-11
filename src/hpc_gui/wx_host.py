"""Host abstraction for wx panel/frame factories."""

from __future__ import annotations


def make_host(parent, *, title, size, embedded):
    """Return (host, finish) where host is a wx.Panel when embedded else a wx.Frame."""
    try:
        import wx
    except ImportError as exc:
        raise RuntimeError("wxPython is not installed") from exc

    if embedded:
        host = wx.Panel(parent)

        def set_host_title(text):
            host._wx_host_title = text

        class _SyntheticCloseEvent:
            """Stand-in so a panel teardown can reuse the frame EVT_CLOSE handler."""

            def Skip(self):
                pass

            def Veto(self):
                pass

        def bind_host_close(cb):
            host._wx_host_close = lambda event=None: cb(event if event is not None else _SyntheticCloseEvent())

        host._wx_host_title = title
        host._wx_host_close = None
        host.set_host_title = set_host_title
        host.bind_host_close = bind_host_close

        def finish():
            # A wx.Frame auto-expands its single child; a wx.Panel does not, so an
            # embedded host whose builder sized only an inner panel would render
            # collapsed. Give it an expanding sizer unless the builder set one.
            if host.GetSizer() is None:
                children = host.GetChildren()
                if children:
                    sizer = wx.BoxSizer(wx.VERTICAL)
                    for child in children:
                        sizer.Add(child, 1, wx.EXPAND)
                    host.SetSizer(sizer)
            host.Layout()

        return host, finish
    else:
        host = wx.Frame(parent, title=title, size=size)
        from hpc_gui.wx_debug_telemetry import install_optional_window_telemetry

        install_optional_window_telemetry(host)

        def set_host_title(text):
            host.SetTitle(text)

        def bind_host_close(cb):
            host.Bind(wx.EVT_CLOSE, cb)

        host.set_host_title = set_host_title
        host.bind_host_close = bind_host_close
        host._wx_host_title = title
        host._wx_host_close = None

        def finish():
            fit_frame_to_display(wx, host)
            host.Show()

        return host, finish


def fit_frame_to_display(wx, frame) -> None:
    """Keep a top-level window inside its display's work area (1366x768 laptops)."""
    try:
        index = wx.Display.GetFromWindow(frame)
        area = wx.Display(index if index >= 0 else 0).GetClientArea()
        size = frame.GetSize()
        minimum = frame.GetMinSize()
        if minimum.width > area.width or minimum.height > area.height:
            frame.SetMinSize(wx.Size(min(minimum.width, area.width), min(minimum.height, area.height)))
        width, height = min(size.width, area.width), min(size.height, area.height)
        if (width, height) != (size.width, size.height):
            frame.SetSize(wx.Size(width, height))
        position = frame.GetPosition()
        if not area.Contains(position) or position.x + width > area.right + 1 or position.y + height > area.bottom + 1:
            frame.CentreOnScreen()
    except Exception:
        pass


__all__ = ["make_host", "fit_frame_to_display"]
