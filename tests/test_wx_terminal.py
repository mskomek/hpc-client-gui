from pathlib import Path

import pytest

from hpc_gui.wx_terminal import TerminalModel


@pytest.mark.unit
@pytest.mark.wx
@pytest.mark.semantic
def test_terminal_control_codes_resize_find_clear_and_font():
    sent, sizes = [], []
    model = TerminalModel(sent.append, lambda columns, rows: sizes.append((columns, rows)))
    assert model.key_input("C") == "\x03"
    assert model.key_input("D") == "\x04"
    assert model.key_input("Z") == "\x1a"
    assert model.key_input("C", shift=True) == "copy"
    assert model.resize(800, 360) == type(model.resize(800, 360))(100, 20)
    model.receive("hello ANSI\x1b[31merror")
    assert model.find("error") >= 0 and sizes[-1] == (100, 20)
    model.change_font_size(-20)
    assert model.font_size == 6
    model.clear()
    assert model.text == ""


@pytest.mark.audit
@pytest.mark.wx
def test_wx_terminal_keeps_ssh_renderer_optional():
    source = "\n".join(
        Path(f"src/hpc_gui/{name}").read_text(encoding="utf-8")
        for name in ("wx_terminal.py", "wx_terminal_text.py", "wx_terminal_detached.py")
    )
    webview_io = Path("src/hpc_gui/wx_terminal_webview_io.py").read_text(encoding="utf-8")
    bridge = Path("src/hpc_gui/assets/terminal/wx_bridge.js").read_text(encoding="utf-8")
    assert "from PySide6" not in source and "import wx" in source
    assert "ssh.send_shell_input" in source and "ssh.resize_shell_pty" in source
    assert "wx.ID_CANCEL" in source and "status_disconnected" in source
    assert "lifecycle.register_cleanup(close)" in source
    assert "render_output" in source
    assert "event.ControlDown()" in source and "text.Copy()" in source
    assert "terminal.write" in bridge and "terminal.paste" in bridge
    assert "def hpc_write" in webview_io and "def hpc_paste" in webview_io
