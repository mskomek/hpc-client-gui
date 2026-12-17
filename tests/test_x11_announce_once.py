"""Announce-once, deferred-mount, CLI and generation-path tests for the X11 line."""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import pytest

from hpc_gui import x11_session_support as support
from hpc_gui.core.i18n import current_language, load_language, t
from hpc_gui.ssh.shell_session import InteractiveShellSession
from hpc_gui.ssh.x11_forwarding import X11Status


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


def _ssh_with(opener_or_status, *, session=None, subscribers=None, output_cb=None):
    ssh = SimpleNamespace()
    ssh.x11 = opener_or_status
    ssh._shell_session = session
    ssh._wx_output_subscribers = [] if subscribers is None else subscribers
    ssh._shell_output_cb = output_cb
    return ssh


def _real_opener():
    from hpc_gui.ssh.x11_shell import X11ShellOpener

    opener = X11ShellOpener(log=lambda _message: None)
    opener.set_target_provider(None)  # deterministic: no_local_server
    return opener


def _invoke(opener):
    wrapper = SimpleNamespace(
        info=SimpleNamespace(x11_forwarding=True),
        client=SimpleNamespace(invoke_shell=lambda **_kwargs: object()),
        log=lambda _message: None,
    )
    return opener.invoke_shell(wrapper)


def test_two_attach_calls_emit_one_line():
    load_language("en")
    opener = _real_opener()
    _invoke(opener)
    received: list[str] = []
    ssh = _ssh_with(opener, subscribers=[received.append])
    first = support.announce_x11_status(ssh)
    assert first is not None
    assert received == [first]
    # Same shell attached again (retry / re-attach): no second line.
    second = support.announce_x11_status(ssh)
    assert second is None
    assert received == [first]


def test_new_shell_start_emits_again():
    load_language("en")
    opener = _real_opener()
    _invoke(opener)
    received: list[str] = []
    ssh = _ssh_with(opener, subscribers=[received.append])
    first = support.announce_x11_status(ssh)
    assert first is not None
    _invoke(opener)  # fresh shell start: new sequence value
    second = support.announce_x11_status(ssh)
    assert second is not None
    assert received == [first, second]


def test_announce_goes_through_shell_session_path():
    """The line is delivered via _handle_output, not past the session."""
    load_language("en")
    opener = _real_opener()
    _invoke(opener)
    received: list[str] = []
    session = InteractiveShellSession(
        invoke_shell=lambda **_kwargs: None, on_output=received.append, defer_output=False
    )
    subscribers: list = []
    ssh = _ssh_with(opener, session=session, subscribers=subscribers)
    line = support.announce_x11_status(ssh)
    assert line is not None
    assert received == [line]
    assert subscribers == [], "must not bypass the shell session delivery path"


def test_deferred_mount_pattern_announces_after_motd():
    """Deferred terminal: announce buffers, activate flushes MOTD first."""
    load_language("en")
    opener = _real_opener()
    _invoke(opener)
    received: list[str] = []
    session = InteractiveShellSession(
        invoke_shell=lambda **_kwargs: None, on_output=received.append, defer_output=True
    )
    ssh = _ssh_with(opener, session=session, subscribers=[])
    session._handle_output("MOTD\n")
    line = support.announce_x11_status(ssh)
    assert line is not None
    assert received == [], "nothing may leak before the terminal is attached"
    session.activate_output()
    assert received == ["MOTD\n", line]


def test_no_delivery_path_returns_none_and_warns(caplog):
    load_language("en")
    opener = _real_opener()
    _invoke(opener)
    ssh = _ssh_with(opener, subscribers=[])
    with caplog.at_level(logging.WARNING, logger="hpc_gui.x11_session_support"):
        assert support.announce_x11_status(ssh) is None
    assert any("terminal" in record.getMessage().lower() for record in caplog.records)


def test_unknown_state_logs_warning_and_shows_generic_line(caplog):
    load_language("en")

    class _FakeX11:
        def __init__(self) -> None:
            self.status = X11Status("time-tunnel", "mystery")
            self._shell_seq = 7

    received: list[str] = []
    ssh = _ssh_with(_FakeX11(), subscribers=[received.append])
    with caplog.at_level(logging.WARNING, logger="hpc_gui.x11_session_support"):
        line = support.announce_x11_status(ssh)
    assert line is not None
    generic = t("x11.status_unknown")
    assert "[x11" not in generic and "[missing" not in generic
    assert generic in line
    assert received == [line]
    assert any("unknown" in record.getMessage().lower() for record in caplog.records), [
        record.getMessage() for record in caplog.records
    ]


def test_cli_prints_status_line_once(capsys, monkeypatch):
    """Interactive CLI connects print the same translated line exactly once."""
    load_language("en")
    from hpc_gui.cli import session as cli_session

    class FakeSSH:
        def __init__(self, info=None, logger=None, shell_output_cb=None, **_kwargs):
            self._shell_output_cb = shell_output_cb
            self._shell_session = None
            self._wx_output_subscribers: list = []
            self.x11 = SimpleNamespace(
                status=X11Status("ok", ""),
                _shell_seq=3,
                set_target_provider=lambda _provider: None,
            )

        def connect(self) -> None:
            pass

        def activate_shell_output(self) -> None:
            pass

        def close(self) -> None:
            pass

    class FakeFiles:
        def __init__(self, _ssh):
            pass

        def close(self) -> None:
            pass

    monkeypatch.setattr(cli_session, "build_ssh_conn_info", lambda _args: SimpleNamespace(x11_forwarding=True))
    monkeypatch.setattr(cli_session, "SSHClientWrapper", FakeSSH)
    monkeypatch.setattr(cli_session, "SSHFilesBackend", FakeFiles)
    args = SimpleNamespace(group="terminal", transport="sftp", verbose=False, profile="")
    opened = cli_session.CLISession.open(args)
    opened.close()
    out = capsys.readouterr().out
    assert t("x11.status_ok") in out
    assert out.count(t("x11.status_ok")) == 1
