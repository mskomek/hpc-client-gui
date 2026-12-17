"""Keyboard event encoding shared by isolated packaged smoke probes."""

from __future__ import annotations


def send_smoke_text(keyboard, wx_module, text: str) -> bool:
    """Type ASCII through wx key events for GTK builds lacking ``Text``."""
    sent = True
    for character in text:
        keycode = ord(character.lower()) if character.isalpha() else ord(character)
        modifiers = wx_module.MOD_SHIFT if character.isupper() else wx_module.MOD_NONE
        sent = bool(keyboard.Char(keycode, modifiers)) and sent
    return bool(sent and keyboard.Char(wx_module.WXK_RETURN))
