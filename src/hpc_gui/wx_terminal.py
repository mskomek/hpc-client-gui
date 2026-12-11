"""wx-compatible terminal model and optional text adapter."""

from __future__ import annotations


from hpc_gui.wx_terminal_model import TerminalModel, TerminalSize
from hpc_gui.wx_terminal_detached import close_session_terminals, show_detached_terminal


def build_terminal_panel(
    parent, *, model: TerminalModel | None = None, ssh=None, send_input=None,
    resize_pty=None, lifecycle=None
):
    """Build the preferred WebView renderer, then the compatible TextCtrl fallback."""
    try:
        from hpc_gui.wx_terminal_webview import build_terminal_panel as build_webview

        return build_webview(
            parent, model=model, ssh=ssh, send_input=send_input,
            resize_pty=resize_pty, lifecycle=lifecycle
        )
    except Exception:
        from hpc_gui.wx_terminal_text import build_text_terminal_panel

        return build_text_terminal_panel(
            parent, model=model, ssh=ssh, send_input=send_input,
            resize_pty=resize_pty, lifecycle=lifecycle
        )


def show_terminal(
    parent=None,
    send_input=None,
    resize_pty=None,
    *,
    ssh=None,
    lifecycle=None,
    session_owner=None,
    session_generation=None,
) -> int:
    model = TerminalModel(
        getattr(ssh, "send_shell_input", send_input) if ssh is not None else send_input,
        getattr(ssh, "resize_shell_pty", resize_pty) if ssh is not None else resize_pty,
    )

    def build_panel(frame, *, ssh, send_input, resize_pty):
        frame._terminal_model = model
        return build_terminal_panel(
            frame,
            model=model,
            ssh=ssh,
            send_input=send_input,
            resize_pty=resize_pty,
            lifecycle=None,
        )

    return show_detached_terminal(
        parent,
        ssh=ssh,
        send_input=send_input,
        resize_pty=resize_pty,
        lifecycle=lifecycle,
        build_panel=build_panel,
        session_owner=session_owner,
        session_generation=session_generation,
    )


__all__ = [
    "TerminalModel", "TerminalSize", "build_terminal_panel", "show_terminal",
    "close_session_terminals",
]
