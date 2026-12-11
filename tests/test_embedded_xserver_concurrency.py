"""Concurrency for the embedded X server: one start, non-blocking status.

Event-controlled fake spawn; no real processes, sockets or sleeps.
Injected clock advances on fake sleep.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from hpc_gui.services import embedded_xserver as ex
from hpc_gui.services.embedded_xserver import EmbeddedXServer

pytestmark = pytest.mark.unit

COOKIE = bytes(range(1, 17))


class FakeClock:
    def __init__(self) -> None:
        self.now = 2000.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, delay: float) -> None:
        self.sleeps.append(delay)
        self.now += delay


class FakeProc:
    _next_pid = 9000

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


def _make_server(monkeypatch, exe, clock, **kw):
    srv = EmbeddedXServer(
        bind_probe=kw.get("bind_probe", lambda port: True),
        listen_probe=kw.get("listen_probe", lambda port: False),
        ready_probe=kw.get("ready_probe", lambda port: True),
        auth_probe=kw.get("auth_probe", lambda port: 0),
        clock=clock, sleep=clock.sleep,
    )
    monkeypatch.setattr(srv, "find_exe", lambda: (exe, "bundled"))
    monkeypatch.setattr(ex, "_new_cookie", lambda: COOKIE)
    monkeypatch.setattr(ex.socket, "gethostname", lambda: "testhost")
    return srv


def test_concurrent_callers_share_one_start(dirs, monkeypatch, tmp_path):
    import time as _time

    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    clock = FakeClock()
    entered = threading.Event()
    release = threading.Event()
    srv = _make_server(monkeypatch, exe, clock)
    suffixes = (f"s{i:08x}" for i in range(10))
    monkeypatch.setattr(ex, "_new_auth_suffix", lambda: next(suffixes))
    proc = FakeProc()
    calls: list = []

    def fake_spawn(exe_arg, args, **kwargs):
        calls.append(list(args))
        entered.set()
        assert release.wait(timeout=5.0)
        return proc

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    results: list = []

    def worker():
        results.append(srv.ensure_started(timeout=5.0))

    threads = [threading.Thread(target=worker) for _ in range(6)]
    for thread in threads:
        thread.start()
    assert entered.wait(timeout=5.0)
    # Short bounded pause so followers can block on the start condition
    # before the starter is released; no 5 s burn, every wait keeps a timeout.
    _time.sleep(0.2)
    assert len(calls) == 1
    release.set()
    for thread in threads:
        thread.join(timeout=5.0)
    assert len(calls) == 1
    assert len(results) == 6 and all(item is results[0] for item in results)
    assert results[0] is not None


def test_status_returns_at_once_while_start_blocked(
    dirs, monkeypatch, tmp_path
):
    import time as _time

    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    clock = FakeClock()
    entered = threading.Event()
    release = threading.Event()
    srv = _make_server(monkeypatch, exe, clock)
    monkeypatch.setattr(ex, "_new_auth_suffix", lambda: "blocked1")
    proc = FakeProc()

    def fake_spawn(exe_arg, args, **kwargs):
        entered.set()
        release.wait(timeout=5.0)
        return proc

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    holder: list = []

    def starter():
        holder.append(srv.ensure_started(timeout=5.0))

    thread = threading.Thread(target=starter)
    thread.start()
    assert entered.wait(timeout=5.0)
    start = _time.monotonic()
    status = srv.status()
    elapsed = _time.monotonic() - start
    assert status.running is False
    assert elapsed < 2.0
    release.set()
    thread.join(timeout=5.0)
    assert holder and holder[0] is not None


def test_stop_during_start_aborts(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    clock = FakeClock()
    entered = threading.Event()
    release = threading.Event()
    srv = _make_server(monkeypatch, exe, clock)
    monkeypatch.setattr(ex, "_new_auth_suffix", lambda: "abort99")
    proc = FakeProc()
    spawned: list = []

    def fake_spawn(exe_arg, args, **kwargs):
        entered.set()
        release.wait(timeout=5.0)
        spawned.append(proc)
        return proc

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    holder: list = []

    def starter():
        holder.append(srv.ensure_started(timeout=5.0))

    thread = threading.Thread(target=starter)
    thread.start()
    assert entered.wait(timeout=5.0)
    srv.stop()
    release.set()
    thread.join(timeout=5.0)
    assert holder == [None]
    assert proc.kill_calls == 1 and proc.wait_calls
    assert list((dirs.data / "x11").glob("Xauthority.*")) == []
    assert srv.status().running is False


def test_stop_race_old_never_deletes_new(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    clock = FakeClock()
    srv = EmbeddedXServer(
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: True,
        auth_probe=lambda port: 0,
        clock=clock, sleep=clock.sleep,
    )
    monkeypatch.setattr(srv, "find_exe", lambda: (exe, "bundled"))
    monkeypatch.setattr(ex, "_new_cookie", lambda: COOKIE)
    monkeypatch.setattr(ex.socket, "gethostname", lambda: "testhost")
    suffixes = iter(["old00001", "new00002"])
    monkeypatch.setattr(ex, "_new_auth_suffix", lambda: next(suffixes))
    old_proc, new_proc = FakeProc(), FakeProc()
    procs = iter([old_proc, new_proc])
    monkeypatch.setattr(
        ex, "spawn_vcxsrv_process", lambda *a, **k: next(procs)
    )
    first = srv.ensure_started(timeout=2.0)
    assert first is not None
    old_files = list((dirs.data / "x11").glob("Xauthority.*"))
    assert len(old_files) == 1
    # Simulate an old stop that captured the first path racing a new start:
    # stop first, then start again; the old file is gone but the new one lives.
    old_path = old_files[0]
    srv.stop()
    assert not old_path.exists()
    second = srv.ensure_started(timeout=2.0)
    assert second is not None and second is not first
    new_files = list((dirs.data / "x11").glob("Xauthority.*"))
    assert len(new_files) == 1 and new_files[0] != old_path
    assert new_files[0].exists()
    # Re-deleting the old path (stale stop retry) cannot touch the new file.
    from hpc_gui.services.embedded_xserver_launch import _remove_quietly

    _remove_quietly(old_path)
    assert new_files[0].exists()
    assert os.getpid() is not None
