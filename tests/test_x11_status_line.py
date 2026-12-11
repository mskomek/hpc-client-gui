"""One local X11 status line reaches the terminal subscribers exactly once."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from hpc_gui import x11_session_support as support
from hpc_gui.core.i18n import load_language, t
from hpc_gui.ssh.x11_forwarding import X11Status


class _FakeX11:
    def __init__(self, state: str) -> None:
        self.status = X11Status(state, f"reason-{state}")


class _FakeSSH:
    def __init__(self, state: str) -> None:
        self.x11 = _FakeX11(state)
        self._wx_output_subscribers: list = []
        self.remote_calls: list[str] = []

    def send_shell_text(self, text: str) -> bool:  # must never be used
        self.remote_calls.append(text)
        return True

    def send_shell_input(self, data: str) -> bool:  # must never be used
        self.remote_calls.append(data)
        return True


_EXPECTED_KEYS = {
    "ok": "x11.status_ok",
    "refused": "x11.status_refused",
    "no_local_server": "x11.status_no_server",
    "no_local_cookie": "x11.status_no_cookie",
}


def _check_state(state: str, lang: str) -> None:
    previous = None
    try:
        from hpc_gui.core.i18n import current_language

        previous = current_language()
    except Exception:
        previous = None
    try:
        load_language(lang)
        expected = t(_EXPECTED_KEYS[state])
        assert "[x11." not in expected and "[missing" not in expected
        ssh = _FakeSSH(state)
        received: list[str] = []
        ssh._wx_output_subscribers.append(received.append)
        line = support.announce_x11_status(ssh)
        assert line is not None
        assert len(received) == 1
        assert received[0] == line
        assert expected in line
        assert "\x1b[" in line  # dim/colour ANSI for readability
        assert ssh.remote_calls == []  # never sent to the remote shell
    finally:
        if previous in ("en", "tr"):
            try:
                load_language(previous)
            except Exception:
                pass


def test_status_lines_en():
    for state in ("ok", "refused", "no_local_server", "no_local_cookie"):
        _check_state(state, "en")


def test_status_lines_tr():
    for state in ("ok", "refused", "no_local_server", "no_local_cookie"):
        _check_state(state, "tr")


def test_off_state_emits_nothing():
    ssh = _FakeSSH("off")
    received: list[str] = []
    ssh._wx_output_subscribers.append(received.append)
    assert support.announce_x11_status(ssh) is None
    assert received == []
    assert ssh.remote_calls == []


def test_status_text_matches_spec():
    load_language("en")
    assert t("x11.status_ok").startswith("[X11] Ready.")
    assert "xclock" in t("x11.status_ok")
    assert "did not allow" in t("x11.status_refused")
    assert "setup guide" in t("x11.status_no_server").lower()
    assert "xauth" in t("x11.status_no_cookie").lower()
