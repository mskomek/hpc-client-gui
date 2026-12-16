"""Helpers for text passed to wx controls that interpret mnemonics."""


def wx_mnemonic_text(value: str) -> str:
    """Escape literal ampersands for wx labels without changing source text."""
    return str(value).replace("&", "&&")


__all__ = ["wx_mnemonic_text"]
