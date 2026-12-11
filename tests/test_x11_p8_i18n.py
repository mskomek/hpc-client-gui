"""i18n parity for piece 8 keys (en/tr together, natural Turkish)."""

from __future__ import annotations

import json
import string
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


def _load(lang: str) -> dict:
    return json.loads(
        (ROOT / "src" / "hpc_gui" / "i18n" / f"{lang}.json").read_text(encoding="utf-8")
    )


def _flatten(value: dict, prefix: str = "") -> dict[str, str]:
    result: dict[str, str] = {}
    for key, item in value.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(item, dict):
            result.update(_flatten(item, path))
        else:
            result[path] = item
    return result


def test_p8_keys_equal_and_fields_match():
    en = _flatten(_load("en"))
    tr = _flatten(_load("tr"))
    expected = [
        "login.x11_trusted",
        "login.x11_trusted_tip",
        "x11.status_ok_trusted",
        "x11.status_ok_restricted",
        "x11.status_untrusted_failed",
        "x11setup.trusted_note",
        "settings.x11_share_clipboard_label",
        "settings.x11_share_clipboard_tip",
    ]
    for key in expected:
        assert key in en, f"missing en key: {key}"
        assert key in tr, f"missing tr key: {key}"
        assert "[%s]" % key not in (en[key], tr[key])
    for key in expected:
        en_fields = {n for _, n, _, _ in string.Formatter().parse(en[key]) if n}
        tr_fields = {n for _, n, _, _ in string.Formatter().parse(tr[key]) if n}
        assert en_fields == tr_fields, key


def test_p8_turkish_is_natural():
    tr = _flatten(_load("tr"))
    assert "Güvenilir X11" in tr["login.x11_trusted"]
    assert "tuş vuruşlarını" in tr["login.x11_trusted_tip"]
    assert "kısıtlı" in tr["x11.status_ok_restricted"].lower()
    assert "güvenilir" in tr["x11.status_ok_trusted"].lower()
    assert "pano" in tr["settings.x11_share_clipboard_label"].lower()
    assert "Pencere" in tr["x11setup.trusted_note"] or "pencere" in tr["x11setup.trusted_note"].lower()


def test_p8_status_and_guide_strings_sane():
    en = _flatten(_load("en"))
    assert "restricted" in en["x11.status_ok_restricted"].lower()
    assert "trusted" in en["x11.status_ok_trusted"].lower()
    assert "Trusted X11" in en["x11.status_untrusted_failed"]
    assert "ssh -X" in en["x11setup.trusted_note"]
    assert "clipboard" in en["settings.x11_share_clipboard_tip"].lower()
    assert "cookies" not in en["x11.status_ok_restricted"].lower()
    assert "cookies" not in en["x11.status_ok_trusted"].lower()
