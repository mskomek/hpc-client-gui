"""Pure content tests for the X11 setup guide (no wx needed)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import pytest

from hpc_gui.core.i18n import current_language, load_language, t
from hpc_gui.wx_x11_setup_content import build_howto_lines, build_local_lines


@pytest.fixture(autouse=True)
def _restore_language():
    try:
        previous = current_language()
    except Exception:
        previous = None
    yield
    if previous in ("en", "tr"):
        try:
            load_language(previous)
        except Exception:
            pass


def _windows_available():
    return {
        "platform": "windows",
        "available": True,
        "source": "bundled",
        "running": True,
        "last_error": "",
    }


def test_source_shown_once_translated():
    for lang in ("en", "tr"):
        load_language(lang)
        lines, _details = build_local_lines("windows", _windows_available(), t)
        body = "\n".join(lines)
        assert body.count(t("x11setup.source_label").split("{")[0].strip()) == 1
        assert "(bundled)" not in body and "(kurulu" not in body


def test_last_error_has_beginner_line_plus_details():
    load_language("en")
    state = dict(_windows_available(), running=False, last_error="VcXsrv on :12 did not answer in time")
    lines, details = build_local_lines("windows", state, t)
    body = "\n".join(lines)
    assert t("x11setup.last_error_note") in body
    assert "VcXsrv on :12 did not answer in time" not in body
    assert details is not None
    assert "VcXsrv on :12 did not answer in time" in details
    assert details.startswith(t("x11setup.details_label").split("{")[0].strip())


def test_numbers_come_from_code_not_strings():
    import json

    for lang in ("en", "tr"):
        catalog = json.loads((ROOT / "src" / "hpc_gui" / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))
        for key, value in catalog["x11setup"].items():
            assert not value[:1].isdigit(), key


def test_howto_steps_numbered_by_code():
    load_language("en")
    lines = build_howto_lines(t)
    assert [line.split(".")[0] for line in lines] == ["1", "2", "3", "4"]
    assert t("x11setup.howto_step1") in lines[0]


def test_linux_and_macos_bodies_have_status_and_steps():
    load_language("en")
    lines, _ = build_local_lines(
        "linux", {"platform": "linux", "has_display": False, "has_xauth": True}, t
    )
    assert lines[0].startswith("✗")
    assert lines[1].startswith("1. ") and lines[2].startswith("2. ")
    lines, _ = build_local_lines("macos", {"platform": "macos", "has_display": False, "has_xauth": False}, t)
    assert lines[0].startswith("✗")
    assert lines[1].startswith("1. ") and lines[3].startswith("3. ")
    lines, _ = build_local_lines("macos", {"platform": "macos", "has_display": True, "has_xauth": True}, t)
    assert lines[0].startswith("✓")


def test_no_url_or_jargon_in_bodies():
    for lang in ("en", "tr"):
        load_language(lang)
        states = [
            ("windows", _windows_available()),
            ("windows", {"platform": "windows", "available": False}),
            ("linux", {"platform": "linux", "has_display": False, "has_xauth": True}),
            ("linux", {"platform": "linux", "has_display": True, "has_xauth": False}),
            ("linux", {"platform": "linux", "has_display": True, "has_xauth": True}),
            ("macos", {"platform": "macos", "has_display": False, "has_xauth": False}),
            ("macos", {"platform": "macos", "has_display": True, "has_xauth": True}),
        ]
        for platform, state in states:
            lines, details = build_local_lines(platform, state, t)
            for text in list(lines) + ([details] if details else []) + build_howto_lines(t):
                lowered = text.lower()
                assert "http" not in lowered, (lang, platform, text)
                assert "127.0.0.1" not in text, (lang, platform, text)
                assert "loopback" not in lowered, (lang, platform, text)
                assert "geri döngü" not in lowered, (lang, platform, text)
                assert "source run" not in lowered, (lang, platform, text)
                assert "kaynak çalıştırma" not in lowered, (lang, platform, text)
