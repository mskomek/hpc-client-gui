"""Stop, provider and status for the embedded X server.

All fakes: spawn, probes, clock/sleep, app dirs. No real process,
socket or sleep is ever used.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from hpc_gui.services import embedded_xserver as ex
from hpc_gui.services.embedded_xserver import EmbeddedXServer
from hpc_gui.ssh.x11_target import X11Target

pytestmark = pytest.mark.unit

COOKIE = bytes(range(1, 17))


class FakeClock:
    def __init__(self) -> None:
        self.now = 3000.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, delay: float) -> None:
        self.sleeps.append(delay)
        self.now += delay

    def advance(self, delay: float) -> None:
        self.now += delay


class FakeProc:
    _next_pid = 7000

    def __init__(self, exit_code=None, hang_wait=False):
        FakeProc._next_pid += 1
        self.pid = FakeProc._next_pid
        self._exit_code = exit_code
        self._hang_wait = hang_wait
        self.terminate_calls = 0
        self.kill_calls = 0
        self.wait_calls: list = []

    def poll(self):
        return self._exit_code

    def terminate(self):
        self.terminate_calls += 1
        if not self._hang_wait:
            self._exit_code = 0

    def kill(self):
        self.kill_calls += 1
        if not self._hang_wait:
            self._exit_code = 9

    def wait(self, timeout=None):
        self.wait_calls.append(timeout)
        if self._exit_code is None and self._hang_wait:
            raise subprocess.TimeoutExpired("vcxsrv", timeout)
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
        ex.process_registry, "unregister", lambda pid: unregistered.append(pid)
    )
    return SimpleNamespace(
        data=data_dir, logs=log_dir,
        registered=registered, unregistered=unregistered,
    )


def _stub_exe(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"stub")
    return path


def _server(monkeypatch, exe, clock=None, **probes):
    clock = clock or FakeClock()
    srv = EmbeddedXServer(
        clock=clock, sleep=clock.sleep,
        pid_alive=probes.pop("pid_alive", lambda pid: True),
        auth_probe=probes.pop("auth_probe", lambda port: 0),
        **probes,
    )
    monkeypatch.setattr(srv, "find_exe", lambda: (exe, "bundled"))
    monkeypatch.setattr(ex, "_new_cookie", lambda: COOKIE)
    monkeypatch.setattr(ex.socket, "gethostname", lambda: "testhost")
    monkeypatch.setattr(ex, "_new_auth_suffix", lambda: "b2c3d4e5")
    return srv, clock


def _start_ok(dirs, monkeypatch, tmp_path, **kwargs):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    state = {"started": False}
    srv, _clock = _server(
        monkeypatch, exe,
        bind_probe=kwargs.get("bind_probe", lambda port: True),
        listen_probe=kwargs.get("listen_probe", lambda port: False),
        ready_probe=kwargs.get("ready_probe", lambda port: state["started"]),
    )
    proc = kwargs.get("proc") or FakeProc()

    def fake_spawn(exe_arg, args, **kwargs2):
        state["started"] = True
        return proc

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    assert srv.ensure_started(timeout=2.0) is not None
    return srv, proc


def test_stop_idempotent_and_owns_process(dirs, monkeypatch, tmp_path):
    srv, proc = _start_ok(dirs, monkeypatch, tmp_path)
    files = list((dirs.data / "x11").glob("Xauthority.*"))
    assert len(files) == 1
    foreign = FakeProc()
    srv.stop()
    assert proc.terminate_calls == 1 and proc.kill_calls == 0
    assert proc.wait_calls == [ex.STOP_WAIT_SECONDS]
    assert dirs.unregistered == [proc.pid]
    assert not files[0].exists()
    assert foreign.terminate_calls == 0 and foreign.kill_calls == 0
    srv.stop()
    assert proc.terminate_calls == 1
    assert dirs.unregistered == [proc.pid]


def test_stop_kills_hung_process(dirs, monkeypatch, tmp_path):
    srv, proc = _start_ok(
        dirs, monkeypatch, tmp_path, proc=FakeProc(hang_wait=True)
    )
    srv.stop()
    assert proc.terminate_calls == 1 and proc.kill_calls == 1
    assert proc.wait_calls == [ex.STOP_WAIT_SECONDS, ex.STOP_WAIT_SECONDS]


def test_stop_without_start_is_noop(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    srv, _clock = _server(monkeypatch, exe)
    srv.stop()
    srv.stop()
    assert dirs.unregistered == []


def test_provider_none_off_windows(monkeypatch):
    monkeypatch.setattr(ex, "_is_windows", lambda: False)
    assert ex.windows_target_provider() is None


def test_provider_delegates_on_windows(monkeypatch):
    target = X11Target(
        kind="tcp", host="127.0.0.1", port=6010,
        cookie=b"x" * 16, display_name="127.0.0.1:10",
    )
    monkeypatch.setattr(ex, "_is_windows", lambda: True)
    monkeypatch.setattr(
        ex, "get_embedded_xserver",
        lambda: SimpleNamespace(ensure_started=lambda timeout=8.0: target),
    )
    assert ex.windows_target_provider() is target


def test_provider_swallows_exception(monkeypatch):
    monkeypatch.setattr(ex, "_is_windows", lambda: True)

    def boom():
        raise RuntimeError("boom")

    monkeypatch.setattr(ex, "get_embedded_xserver", boom)
    assert ex.windows_target_provider() is None


def test_status_lifecycle(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    clock = FakeClock()
    srv, _c = _server(
        monkeypatch, exe, clock=clock,
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: False,
    )
    fresh = srv.status()
    assert (fresh.available, fresh.source, fresh.running) == (True, "bundled", False)
    assert fresh.display is None
    stuck = FakeProc(exit_code=1)
    monkeypatch.setattr(ex, "spawn_vcxsrv_process", lambda *a, **k: stuck)
    assert srv.ensure_started(timeout=0.5) is None
    failed = srv.status()
    assert failed.running is False and failed.last_error != ""
    state = {"started": False}
    srv._listen_probe = lambda port: False
    srv._ready_probe = lambda port: state["started"]
    proc = FakeProc()

    def fake_spawn(exe_arg, args, **kwargs):
        state["started"] = True
        return proc

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    clock.advance(ex.FAILURE_COOLDOWN_SECONDS + 1.0)
    assert srv.ensure_started(timeout=2.0) is not None
    assert srv._last_failure_ts is None
    running = srv.status()
    assert running.running is True and running.display == "127.0.0.1:10"
    assert running.last_error == ""
    srv.stop()
    assert srv.status().running is False


def test_status_reports_no_exe(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    srv, _clock = _server(monkeypatch, exe)
    monkeypatch.setattr(srv, "find_exe", lambda: (None, None))
    status = srv.status()
    assert status.available is False and status.running is False
    assert status.source is None


def test_status_never_starts_server(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    srv, _clock = _server(monkeypatch, exe)
    called = {"spawn": False}

    def fake_spawn(*args, **kwargs):
        called["spawn"] = True
        raise AssertionError("must not start")

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    srv.status()
    assert called["spawn"] is False
