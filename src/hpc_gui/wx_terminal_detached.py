"""Shared detached terminal window creation and ownership."""

from __future__ import annotations

from hpc_gui.core.i18n import subscribe_language_change, t, unsubscribe_language_change
from hpc_gui.wx_view_support import bind_owner_destroy


def show_detached_terminal(
    parent,
    *,
    ssh,
    send_input,
    resize_pty,
    lifecycle,
    build_panel,
    session_owner=None,
    session_generation=None,
):
    """Create one detached terminal and make the frame its sole cleanup owner."""
    try:
        import wx
    except ImportError as exc:
        raise RuntimeError("wxPython is not installed") from exc
    if ssh is None and send_input is None:
        wx.MessageBox(t("login.status_disconnected"), t("login.err_title"), wx.OK | wx.ICON_WARNING)
        return wx.ID_CANCEL
    if ssh is not None:
        send_input = getattr(ssh, "send_shell_input", send_input)
        resize_pty = getattr(ssh, "resize_shell_pty", resize_pty)

    frame = wx.Frame(parent, title=t("help.section_terminal"), size=(900, 600))
    panel = build_panel(frame, ssh=ssh, send_input=send_input, resize_pty=resize_pty)
    sizer = wx.BoxSizer(wx.VERTICAL)
    sizer.Add(panel, 1, wx.EXPAND)
    frame.SetSizer(sizer)
    closed = False

    def refresh_labels(_language=None):
        if not closed:
            try:
                frame.SetTitle(t("help.section_terminal"))
            except (AttributeError, RuntimeError):
                pass

    def dispose():
        nonlocal closed
        if closed:
            return False
        closed = True
        frame._wx_detached_ssh = None
        frame._wx_detached_session_owner = None
        frame._wx_detached_session_generation = None
        try:
            unsubscribe_language_change(refresh_labels)
        except Exception:
            pass
        try:
            close_panel = getattr(panel, "_wx_terminal_close", None)
            if not callable(close_panel):
                close_panel = getattr(panel, "close", None)
            if callable(close_panel):
                close_panel()
        finally:
            unregister = getattr(lifecycle, "unregister_cleanup", None)
            if callable(unregister):
                try:
                    unregister(close)
                except Exception:
                    pass
        return True

    def close(_event=None):
        if not dispose():
            return
        try:
            frame.Destroy()
        except RuntimeError:
            pass

    subscribe_language_change(refresh_labels)
    frame.Bind(wx.EVT_CLOSE, close)
    bind_owner_destroy(wx, frame, dispose)
    frame._wx_detached_ssh = ssh
    frame._wx_detached_session_owner = session_owner
    frame._wx_detached_session_generation = session_generation
    frame._wx_terminal_retire = close
    frame._wx_terminal_panel = panel
    frame._wx_terminal_controls = getattr(panel, "_wx_terminal_controls", {})
    if lifecycle is not None:
        lifecycle.register_cleanup(close)
    if not closed:
        frame.Show()
    return wx.ID_OK


def close_session_terminals(
    parent, ssh, *, session_owner=None, session_generation=None
):
    """Retire matching detached terminals without crossing shell/session owners."""
    if parent is None or ssh is None:
        return
    import wx

    for frame in list(wx.GetTopLevelWindows()):
        if getattr(frame, "_wx_detached_ssh", None) is not ssh:
            continue
        try:
            if frame.GetParent() != parent:
                continue
            if (
                session_owner is not None
                and getattr(frame, "_wx_detached_session_owner", None) is not session_owner
            ):
                continue
            if (
                session_generation is not None
                and getattr(frame, "_wx_detached_session_generation", None)
                != session_generation
            ):
                continue
            retire = getattr(frame, "_wx_terminal_retire", None)
            if callable(retire):
                retire()
        except (AttributeError, RuntimeError):
            pass

