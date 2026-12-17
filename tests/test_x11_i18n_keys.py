"""i18n parity for the new X11 keys and the rewritten stale tips."""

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


def test_new_x11_key_sets_are_equal():
    en = _flatten(_load("en"))
    tr = _flatten(_load("tr"))
    new_keys = sorted(k for k in en if k.startswith("x11.") or k.startswith("x11setup."))
    assert new_keys, "piece 3 must add x11.* and x11setup.* keys"
    for key in new_keys:
        assert key in tr, f"missing tr key: {key}"
    tr_new = sorted(k for k in tr if k.startswith("x11.") or k.startswith("x11setup."))
    assert sorted(new_keys) == tr_new
    for key in new_keys:
        en_fields = {name for _, name, _, _ in string.Formatter().parse(en[key]) if name}
        tr_fields = {name for _, name, _, _ in string.Formatter().parse(tr[key]) if name}
        assert en_fields == tr_fields, key


def test_stale_tips_mention_plink_only_as_bundled():
    en = _flatten(_load("en"))
    tr = _flatten(_load("tr"))
    for key in (
        "login.x11_autodeps_tip",
        "settings.x11_autodeps_tip",
        "login.close_x11_procs_tip",
        "settings.close_x11_procs_tip",
    ):
        for catalog in (en, tr):
            text = catalog[key].lower()
            # plink may be named only as a bundled helper, never as a download.
            if "plink" in text:
                assert any(w in text for w in ("bundle", "built-in", "paket", "içer", "yerleşik")), key
            assert "download" not in text and "indir" not in text, key
            assert "qprocess" not in text, key
        assert "built-in" in en[key].lower() or "built in" in en[key].lower(), key
        assert "yerle" in tr[key].lower(), key


def test_stale_labels_and_vcxsrv_tips_rewritten():
    en = _flatten(_load("en"))
    tr = _flatten(_load("tr"))
    for key in ("login.x11_autodeps_label", "settings.x11_autodeps_label"):
        assert "download" not in en[key].lower(), key
        assert "indir" not in tr[key].lower(), key
        assert "check/download" not in en[key].lower(), key
        assert "kontrol et" not in tr[key].lower(), key
    for key in ("login.close_vcxsrv_tip", "settings.close_vcxsrv_tip"):
        assert "pid" not in en[key].lower(), key
        assert "pid" not in tr[key].lower(), key
        assert "automatically" in en[key].lower(), key
    for catalog in (en, tr):
        for key, text in catalog.items():
            if not key.startswith("x11setup."):
                continue
            lowered = text.lower()
            if "plink" in lowered and key == "x11setup.windows_auto_note":
                # The note states that release packages include plink.
                assert "include" in lowered or "içer" in lowered or "paket" in lowered, key
            elif "plink" in lowered:
                assert key.startswith("x11setup.windows_missing"), key
            assert "qprocess" not in lowered, key


def test_no_http_inside_x11setup_strings():
    for lang in ("en", "tr"):
        catalog = _flatten(_load(lang))
        for key, text in catalog.items():
            if key.startswith("x11setup."):
                assert "http" not in text.lower(), key


def test_no_unused_x11setup_keys():
    import re

    defined = {key for key in _flatten(_load("en")) if key.startswith("x11setup.")}
    assert defined, "x11setup keys must exist"
    src = ROOT / "src" / "hpc_gui"
    hits: set[str] = set()
    for path in src.rglob("*.py"):
        try:
            text = path.read_text(encoding="utf-8")
        except Exception:
            continue
        for match in re.finditer(r"x11setup\.([A-Za-z0-9_]+)", text):
            hits.add("x11setup." + match.group(1))
    unused = sorted(key for key in defined if key not in hits)
    assert not unused, f"unused x11setup keys: {unused}"
