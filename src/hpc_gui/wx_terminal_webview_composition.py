"""Composition entry points for embedded and detached wx WebView terminals."""

from hpc_gui.wx_terminal_text import build_text_terminal_panel
from hpc_gui.wx_terminal_detached import show_detached_terminal


def build_terminal_panel(
    parent,
    *,
    model=None,
    ssh=None,
    send_input=None,
    resize_pty=None,
    lifecycle=None,
    panel_type=None,
    is_available=None,
):
    """Public composition entry — tries WebView, falls back to diagnostic non-parity panel.

    Keeps literal references to ssh.send_shell_input / ssh.resize_shell_pty for test seam.
    """
    # Keep model param for compat but ignore for WebView (xterm is authority)
    # If WebView is available, use it; else fall back to TextCtrl via wx_terminal
    if panel_type is not None and callable(is_available) and is_available():
        try:
            panel = panel_type(parent, ssh=ssh, send_input=send_input, resize_pty=resize_pty, lifecycle=lifecycle)
            # Expose same seam as old panel for shell compatibility
            panel._terminal_model = model  # for compat
            panel._terminal_ssh = ssh
            panel._wx_terminal_close = panel.close
            panel._wx_terminal_set_ssh = panel.set_ssh
            # For tests that call _wx_terminal_render, provide a wrapper that writes to xterm
            def _render_wrap(data):
                panel.hpc_write(data)

            panel._wx_terminal_render = _render_wrap
            from hpc_gui.wx_terminal_clipboard import install_terminal_clipboard_shortcuts

            install_terminal_clipboard_shortcuts(panel)
            # Expose model getter for old tests (may be None)
            if model is not None:
                panel._wx_terminal_model = model
            else:
                # Create a minimal model-like object for compat (clear/find/font)
                class _CompatModel:
                    def __init__(self, panel):
                        self._panel = panel
                        self.text = ""  # not used for rendering, but for find
                        self.font_size = panel._font_size

                    def receive(self, data):
                        self.text += str(data or "")
                        # Do not splitlines — preserve for find
                        if len(self.text) > 50000:
                            self.text = self.text[-50000:]

                    def find(self, q):
                        return self.text.find(q) if q else -1

                    def clear(self):
                        self.text = ""
                        self._panel.hpc_clear()

                    def change_font_size(self, delta):
                        self._panel._change_font(delta)
                        self.font_size = self._panel._font_size
                        return self.font_size

                compat = _CompatModel(panel)
                panel._wx_terminal_model = compat

            return panel
        except Exception:
            # Fall through to TextCtrl fallback
            pass

    panel = build_text_terminal_panel(
        parent,
        model=model,
        ssh=ssh,
        send_input=send_input,
        resize_pty=resize_pty,
        lifecycle=lifecycle,
    )
    panel._wx_terminal_is_webview = False
    panel._wx_terminal_is_parity = False
    return panel


def show_terminal(
    parent=None,
    send_input=None,
    resize_pty=None,
    *,
    ssh=None,
    lifecycle=None,
    panel_type=None,
    is_available=None,
    session_owner=None,
    session_generation=None,
) -> int:
    """Detached terminal — uses same WebView renderer, not TextCtrl divergence."""
    def build_panel(frame, *, ssh, send_input, resize_pty):
        return build_terminal_panel(
            frame,
            ssh=ssh,
            send_input=send_input,
            resize_pty=resize_pty,
            lifecycle=None,
            panel_type=panel_type,
            is_available=is_available,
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


