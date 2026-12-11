"""Untrusted X11 cookie derivation (piece 8).

Mocks ``run`` (subprocess) and the temp file: exact argv for both calls,
XAUTHORITY env, temp deletion on success/failure, list parsing incl.
``#ffff#...#:10`` host column, timeout/non-zero gives None.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from hpc_gui.ssh import x11_untrusted as xu  # noqa: E402

pytestmark = pytest.mark.unit

COOKIE_HEX = "ab" * 16
COOKIE = bytes.fromhex(COOKIE_HEX)


def _completed(returncode=0, stdout=""):
    return subprocess.CompletedProcess(
        args=["xauth"], returncode=returncode, stdout=stdout
    )


class _Recorder:
    def __init__(self, script):
        self.script = list(script)
        self.calls = []
        self.envs = []

    def __call__(self, argv, **kwargs):
        self.calls.append(list(argv))
        self.envs.append(dict(kwargs.get("env") or {}))
        assert kwargs.get("timeout") == 10
        assert "shell" not in kwargs or kwargs.get("shell") is not True
        outcome = self.script.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


def _list_line(host_col="myhost/unix:10"):
    return f"{host_col}  MIT-MAGIC-COOKIE-1  {COOKIE_HEX}\n"


def test_exact_argv_and_env_and_cleanup(tmp_path, monkeypatch):
    created = []

    real_mkstemp = xu.tempfile.mkstemp

    def fake_mkstemp(*a, **k):
        fd, name = real_mkstemp(*a, **k)
        created.append(name)
        return fd, name

    monkeypatch.setattr(xu.tempfile, "mkstemp", fake_mkstemp)
    run = _Recorder(
        [
            _completed(0, ""),
            _completed(0, _list_line()),
        ]
    )
    cookie = xu.derive_untrusted_cookie(
        "myhost:10",
        xauth_exe="/bundle/xauth.exe",
        xauthority="/app/x11/Xauthority.1",
        run=run,
    )
    assert cookie == COOKIE
    assert run.calls[0][:3] == ["/bundle/xauth.exe", "-f", created[0]]
    assert run.calls[0][3:] == [
        "generate", "myhost:10", "MIT-MAGIC-COOKIE-1",
        "untrusted", "timeout", "0",
    ]
    assert run.calls[1][:3] == ["/bundle/xauth.exe", "-f", created[0]]
    assert run.calls[1][3:] == ["list"]
    for env in run.envs:
        assert env.get("XAUTHORITY") == "/app/x11/Xauthority.1"
    assert not Path(created[0]).exists()


def test_inherits_environ_when_no_xauthority(monkeypatch):
    run = _Recorder(
        [_completed(0, ""), _completed(0, _list_line("h/unix:10"))]
    )
    cookie = xu.derive_untrusted_cookie(
        ":10",
        environ={"DISPLAY": ":10", "XAUTHORITY": "/tmp/trusted"},
        run=run,
    )
    assert cookie == COOKIE
    assert run.envs[0].get("XAUTHORITY") == "/tmp/trusted"
    assert run.envs[1].get("XAUTHORITY") == "/tmp/trusted"


def test_temp_deleted_on_generate_failure(tmp_path, monkeypatch):
    created = []
    real_mkstemp = xu.tempfile.mkstemp

    def fake_mkstemp(*a, **k):
        fd, name = real_mkstemp(*a, **k)
        created.append(name)
        return fd, name

    monkeypatch.setattr(xu.tempfile, "mkstemp", fake_mkstemp)
    run = _Recorder([_completed(1, "")])
    assert xu.derive_untrusted_cookie(":10", run=run) is None
    assert created and not Path(created[0]).exists()


def test_temp_deleted_on_list_failure(monkeypatch):
    created = []
    real_mkstemp = xu.tempfile.mkstemp

    def fake_mkstemp(*a, **k):
        fd, name = real_mkstemp(*a, **k)
        created.append(name)
        return fd, name

    monkeypatch.setattr(xu.tempfile, "mkstemp", fake_mkstemp)
    run = _Recorder([_completed(0, ""), _completed(1, "")])
    assert xu.derive_untrusted_cookie(":10", run=run) is None
    assert created and not Path(created[0]).exists()


def test_parses_hash_host_column():
    run = _Recorder(
        [
            _completed(0, ""),
            _completed(0, f"#ffff#7f000001#6010  MIT-MAGIC-COOKIE-1  {COOKIE_HEX}\n"),
        ]
    )
    assert xu.derive_untrusted_cookie("127.0.0.1:10", run=run) == COOKIE


def test_skips_other_protocols_and_bad_hex():
    body = (
        "h/unix:10  XDM-AUTHORIZATION-1  00112233\n"
        "h/unix:10  MIT-MAGIC-COOKIE-1  zzzz\n"
        f"h/unix:10  MIT-MAGIC-COOKIE-1  {COOKIE_HEX}\n"
    )
    run = _Recorder([_completed(0, ""), _completed(0, body)])
    assert xu.derive_untrusted_cookie(":10", run=run) == COOKIE


@pytest.mark.parametrize("failure", ["timeout", "nonzero", "missing", "raises"])
def test_any_failure_gives_none(failure):
    if failure == "timeout":
        run = _Recorder([subprocess.TimeoutExpired("xauth", 10)])
    elif failure == "nonzero":
        run = _Recorder([_completed(1, "")])
    elif failure == "missing":
        run = _Recorder([_completed(0, ""), _completed(0, "no entries\n")])
    else:
        def _raise(*a, **k):
            raise FileNotFoundError("no xauth")

        assert xu.derive_untrusted_cookie(":10", run=_raise) is None
        return
    assert xu.derive_untrusted_cookie(":10", run=run) is None


def test_empty_display_never_runs():
    def _boom(*a, **k):  # pragma: no cover - must not be called
        raise AssertionError("xauth must not run")

    assert xu.derive_untrusted_cookie("   ", run=_boom) is None


def test_no_console_window_flag_used():
    seen = {}

    def run(argv, **kwargs):
        seen["flags"] = kwargs.get("creationflags")
        return _completed(1, "")

    xu.derive_untrusted_cookie(":10", run=run)
    try:
        expected = int(getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:
        expected = 0
    assert seen.get("flags") == expected
