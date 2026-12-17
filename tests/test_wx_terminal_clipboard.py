from pathlib import Path
import os
import sys

import pytest

from hpc_gui.wx_terminal_clipboard import (
    CLIPBOARD_COPY_PREFIX,
    CLIPBOARD_ESCAPE_PREFIX,
    CLIPBOARD_PASTE_REQUEST,
    install_terminal_clipboard_shortcuts,
)


class _Clipboard:
    def __init__(self):
        self.value = ""
        self.open = False

    def Open(self):
        self.open = True
        return True

    def SetData(self, data):
        self.value = data.GetText()
        return True

    def GetData(self, data):
        data.value = self.value
        return True

    def Close(self):
        self.open = False


class _TextData:
    def __init__(self, value=""):
        self.value = value

    def GetText(self):
        return self.value


def test_clipboard_requests_are_local_and_normal_input_reaches_ssh():
    clipboard = _Clipboard()
    wx_module = type("Wx", (), {"TheClipboard": clipboard, "TextDataObject": _TextData})
    sent, pasted = [], []
    panel = type("Panel", (), {
        "_handle_input": lambda _self, data: sent.append(data) or True,
        "hpc_paste": lambda _self, data: pasted.append(data) or True,
    })()
    install_terminal_clipboard_shortcuts(panel, wx_module)

    assert panel._handle_input(CLIPBOARD_COPY_PREFIX + "selected output")
    assert clipboard.value == "selected output" and sent == []
    clipboard.value = "pasted command\n"
    assert panel._handle_input(CLIPBOARD_PASTE_REQUEST)
    assert pasted == ["pasted command\n"] and sent == []
    assert panel._handle_input("echo ready\r")
    assert sent == ["echo ready\r"]
    assert panel._handle_input(CLIPBOARD_ESCAPE_PREFIX + CLIPBOARD_PASTE_REQUEST)
    assert sent[-1] == CLIPBOARD_PASTE_REQUEST
    assert not clipboard.open


def test_webview_bridge_registers_windows_and_macos_clipboard_shortcuts():
    bridge = Path("src/hpc_gui/assets/terminal/wx_bridge.js").read_text(encoding="utf-8")
    assert "attachCustomKeyEventHandler" in bridge
    assert "event.ctrlKey" in bridge and "event.metaKey" in bridge
    assert "clipboardCopyPrefix" in bridge and "clipboardPasteRequest" in bridge


@pytest.mark.gui
@pytest.mark.wx
@pytest.mark.skipif(
    sys.platform != "linux" or os.environ.get("HPC_GUI_TEST_XVFB_ISOLATED") != "1",
    reason="native clipboard probe requires the isolated Linux Xvfb display",
)
def test_native_clipboard_copy_and_paste_roundtrip(wx_app):
    import wx

    from support.wx_clipboard import read_clipboard_text

    class Panel:
        def __init__(self):
            self.pasted = []

        def _handle_input(self, data):
            return True

        def hpc_paste(self, data):
            self.pasted.append(data)
            return True

    def write_clipboard_text(value):
        opened = False
        suppress = wx.LogNull()
        try:
            opened = bool(wx.TheClipboard.Open())
            assert opened, "isolated Xvfb clipboard did not open"
            assert wx.TheClipboard.SetData(wx.TextDataObject(value))
        finally:
            if opened:
                wx.TheClipboard.Close()
            del suppress

    original = None
    try:
        original = read_clipboard_text()
    except AssertionError:
        pass

    panel = Panel()
    install_terminal_clipboard_shortcuts(panel, wx)
    marker = "R28-NATIVE-CLIPBOARD"
    try:
        assert panel._handle_input(CLIPBOARD_COPY_PREFIX + marker)
        assert read_clipboard_text() == marker
        assert panel._handle_input(CLIPBOARD_PASTE_REQUEST)
        assert panel.pasted == [marker]
    finally:
        write_clipboard_text(original or "")
