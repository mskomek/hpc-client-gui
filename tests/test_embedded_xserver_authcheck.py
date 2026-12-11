"""Fail-closed empty-auth self-check for the embedded X server.

All fakes: spawn, probes, clock/sleep, app dirs. No real sockets.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from hpc_gui.services import embedded_xserver as ex
from hpc_gui.services.embedded_xserver import EmbeddedXServer
from hpc_gui.services.embedded_xserver_authcheck import (
    UNAUTH_SETUP_REQUEST,
    auth_selfcheck_reason,
    probe_unauthenticated_setup,
)

pytestmark = pytest.mark.unit

COOKIE = bytes(range(1, 17))


class FakeClock:
    def __init__(self) -> None:
        self.now = 4000.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, delay: float) -> None:
        self.sleeps.append(delay)
        self.now += delay


class FakeProc:
    _next_pid = 12000

    def __init__(self, exit_code=None):
        FakeProc._next_pid += 1
        self.pid = FakeProc._next_pid
        self._exit_code = exit_code
        self.terminate_calls = 0
        self.kill_calls = 0
        self.wait_calls: list = []

    def poll(self):
        return self._exit_code

    def terminate(self):
        self.terminate_calls += 1
        if self._exit_code is None:
            self._exit_code = 0

    def kill(self):
        self.kill_calls += 1
        if self._exit_code is None:
            self._exit_code = 9

    def wait(self, timeout=None):
        self.wait_calls.append(timeout)
        return self._exit_code or 0


@pytest.fixture
def dirs(monkeypatch, tmp_path):
    data_dir = tmp_path / "data"
    log_dir = tmp_path / "logs"
    monkeypatch.setattr(ex, "app_data_dir", lambda: data_dir)
    monkeypatch.setattr(ex, "app_log_dir", lambda: log_dir)
    registered, unregistered = [], []
    monkeypatch.setattr(
        ex.process_registry, "register",
        lambda pid, **kwargs: registered.append((pid, kwargs)),
    )
    monkeypatch.setattr(
        ex.process_registry, "unregister",
        lambda pid: unregistered.append(pid),
    )
    return SimpleNamespace(
        data=data_dir, logs=log_dir,
        registered=registered, unregistered=unregistered,
    )


def _stub_exe(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"stub")
    return path


def _server(monkeypatch, exe, auth_probe, ready_true=True):
    clock = FakeClock()
    srv = EmbeddedXServer(
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: ready_true,
        auth_probe=auth_probe,
        clock=clock, sleep=clock.sleep,
    )
    monkeypatch.setattr(srv, "find_exe", lambda: (exe, "bundled"))
    monkeypatch.setattr(ex, "_new_cookie", lambda: COOKIE)
    monkeypatch.setattr(ex.socket, "gethostname", lambda: "testhost")
    monkeypatch.setattr(ex, "_new_auth_suffix", lambda: "c4d5e6f7")
    return srv


def _spawn_ok(monkeypatch, proc):
    def fake_spawn(exe_arg, args, **kwargs):
        return proc

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)


def test_setup_request_bytes_exact():
    assert len(UNAUTH_SETUP_REQUEST) == 12
    assert UNAUTH_SETUP_REQUEST == (
        b"l\x00\x0b\x00\x00\x00\x00\x00\x00\x00\x00\x00"
    )


def test_classify_probe_bytes():
    assert auth_selfcheck_reason(0) is None
    assert auth_selfcheck_reason(2) is None
    reason = auth_selfcheck_reason(1)
    assert "accepted a connection without" in reason
    assert "stopped for safety" in reason
    assert auth_selfcheck_reason(None) is not None


def test_accepted_stops_and_returns_none(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    srv = _server(monkeypatch, exe, auth_probe=lambda port: 1)
    procs = [FakeProc(), FakeProc(), FakeProc()]
    it = iter(procs)
    calls: list = []

    def fake_spawn(exe_arg, args, **kwargs):
        calls.append(list(args))
        return next(it)

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    assert srv.ensure_started(timeout=2.0) is None
    assert len(calls) == ex.MAX_START_ATTEMPTS
    for proc in procs:
        assert proc.kill_calls == 1 and proc.wait_calls
    assert list((dirs.data / "x11").glob("Xauthority.*")) == []
    for proc in procs:
        assert proc.pid in dirs.unregistered
    assert "accepted a connection without" in srv.status().last_error
    assert "stopped for safety" in srv.status().last_error
    assert srv.status().running is False


def test_timeout_stops_and_returns_none(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")

    def boom(port):
        raise TimeoutError("timed out")

    srv = _server(monkeypatch, exe, auth_probe=boom)
    procs = [FakeProc(), FakeProc(), FakeProc()]
    it = iter(procs)
    calls: list = []

    def fake_spawn(exe_arg, args, **kwargs):
        calls.append(list(args))
        return next(it)

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    assert srv.ensure_started(timeout=2.0) is None
    assert len(calls) == ex.MAX_START_ATTEMPTS
    for proc in procs:
        assert proc.kill_calls == 1 and proc.wait_calls
    assert list((dirs.data / "x11").glob("Xauthority.*")) == []
    for proc in procs:
        assert proc.pid in dirs.unregistered
    assert srv.status().last_error != ""
    assert srv.status().running is False


def test_connection_error_stops(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    srv = _server(monkeypatch, exe, auth_probe=lambda port: None)
    procs = [FakeProc(), FakeProc(), FakeProc()]
    it = iter(procs)
    calls: list = []

    def fake_spawn(exe_arg, args, **kwargs):
        calls.append(list(args))
        return next(it)

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    assert srv.ensure_started(timeout=2.0) is None
    assert len(calls) == ex.MAX_START_ATTEMPTS
    for proc in procs:
        assert proc.kill_calls == 1
    assert list((dirs.data / "x11").glob("Xauthority.*")) == []


def test_refused_returns_normal_target(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    srv = _server(monkeypatch, exe, auth_probe=lambda port: 0)
    proc = FakeProc()
    _spawn_ok(monkeypatch, proc)
    target = srv.ensure_started(timeout=2.0)
    assert target is not None and target.port == 6010
    assert srv.status().running is True
    assert proc.kill_calls == 0


def test_authenticate_byte_returns_normal_target(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    srv = _server(monkeypatch, exe, auth_probe=lambda port: 2)
    proc = FakeProc()
    _spawn_ok(monkeypatch, proc)
    assert srv.ensure_started(timeout=2.0) is not None
    assert proc.kill_calls == 0


def test_probe_runs_after_readiness_before_target(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    events: list[str] = []

    def ready(port):
        events.append("ready")
        return True

    def probe(port):
        events.append("probe")
        assert events[0] == "ready"
        return 0

    clock = FakeClock()
    srv = EmbeddedXServer(
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=ready,
        auth_probe=probe,
        clock=clock, sleep=clock.sleep,
    )
    monkeypatch.setattr(srv, "find_exe", lambda: (exe, "bundled"))
    monkeypatch.setattr(ex, "_new_cookie", lambda: COOKIE)
    monkeypatch.setattr(ex.socket, "gethostname", lambda: "testhost")
    monkeypatch.setattr(ex, "_new_auth_suffix", lambda: "d5e6f7a8")
    proc = FakeProc()
    _spawn_ok(monkeypatch, proc)
    target = srv.ensure_started(timeout=2.0)
    assert target is not None
    assert events == ["ready", "probe"]


def test_auth_failure_retries_until_exhausted(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    srv = _server(monkeypatch, exe, auth_probe=lambda port: 1)
    procs = [FakeProc(), FakeProc(), FakeProc()]
    it = iter(procs)
    calls: list = []

    def fake_spawn(exe_arg, args, **kwargs):
        calls.append(list(args))
        return next(it)

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    assert srv.ensure_started(timeout=2.0) is None
    assert len(calls) == ex.MAX_START_ATTEMPTS
    for proc in procs:
        assert proc.kill_calls == 1 and proc.wait_calls
    assert list((dirs.data / "x11").glob("Xauthority.*")) == []
    for proc in procs:
        assert proc.pid in dirs.unregistered
    assert "accepted a connection without" in srv.status().last_error


def test_auth_failure_first_then_success_uses_second(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    answers = iter([1, 0])
    srv = _server(monkeypatch, exe, auth_probe=lambda port: next(answers))
    first, second = FakeProc(), FakeProc()
    procs = iter([first, second])
    calls: list = []

    def fake_spawn(exe_arg, args, **kwargs):
        calls.append(list(args))
        return next(procs)

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    target = srv.ensure_started(timeout=2.0)
    assert target is not None
    assert target.port == 6000 + 11
    assert len(calls) == 2
    assert first.kill_calls == 1 and first.wait_calls
    assert first.pid in dirs.unregistered
    assert second.kill_calls == 0
    assert dirs.registered and dirs.registered[0][0] == second.pid
    files = list((dirs.data / "x11").glob("Xauthority.*"))
    assert len(files) == 1


def test_real_probe_is_default():
    import inspect

    sig = inspect.signature(EmbeddedXServer.__init__)
    default = sig.parameters["auth_probe"].default
    assert default is probe_unauthenticated_setup
