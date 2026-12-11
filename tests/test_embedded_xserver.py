"""Embedded VcXsrv process owner: start, retry, registry, sweep.

All fakes: spawn, probes, clock/sleep, app dirs, platform. No real
process, socket or sleep is ever used.
"""

from __future__ import annotations

import os
import struct
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from hpc_gui.services import embedded_xserver as ex
from hpc_gui.services.embedded_xserver import EmbeddedXServer

pytestmark = pytest.mark.unit

COOKIE = bytes(range(1, 17))


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, delay: float) -> None:
        self.sleeps.append(delay)
        self.now += delay

    def advance(self, delay: float) -> None:
        self.now += delay


class FakeProc:
    _next_pid = 5000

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


def _server(monkeypatch, exe, clock=None, source="bundled", **probes):
    clock = clock or FakeClock()
    srv = EmbeddedXServer(
        clock=clock, sleep=clock.sleep,
        pid_alive=probes.pop("pid_alive", lambda pid: True),
        auth_probe=probes.pop("auth_probe", lambda port: 0),
        share_clipboard_reader=probes.pop("share_clipboard_reader", lambda: False),
        **probes,
    )
    monkeypatch.setattr(srv, "find_exe", lambda: (exe, source))
    monkeypatch.setattr(ex, "_new_cookie", lambda: COOKIE)
    monkeypatch.setattr(ex.socket, "gethostname", lambda: "testhost")
    monkeypatch.setattr(ex, "_new_auth_suffix", lambda: "a1b2c3d4")
    return srv, clock


def _auth_bytes(cookie: bytes, display: int, host: str = "testhost") -> bytes:
    disp = str(display).encode("ascii")
    name = b"MIT-MAGIC-COOKIE-1"
    out = bytearray()
    addrs: list[tuple[int, bytes]] = []
    if host:
        addrs.append((256, host.encode("ascii")))
    addrs.append((0, bytes([127, 0, 0, 1])))
    addrs.append((65535, b""))
    for family, addr in addrs:
        out += struct.pack(">H", family)
        out += struct.pack(">H", len(addr)) + addr
        out += struct.pack(">H", len(disp)) + disp
        out += struct.pack(">H", len(name)) + name
        out += struct.pack(">H", len(cookie)) + cookie
    return bytes(out)


def _expected(target) -> bytes:
    return _auth_bytes(COOKIE, target.port - 6000)


def test_xauthority_bytes_atomic_and_secret(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    started = {"value": False}
    srv, _clock = _server(
        monkeypatch, exe,
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: started["value"],
    )
    proc = FakeProc()

    def spawn_and_start(exe_arg, args, **kwargs):
        started["value"] = True
        return proc

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", spawn_and_start)
    target = srv.ensure_started(timeout=2.0)
    assert target is not None
    files = list((dirs.data / "x11").glob("Xauthority.*"))
    assert len(files) == 1
    auth_path = files[0]
    assert auth_path.name.startswith(f"Xauthority.{os.getpid()}.")
    assert auth_path.read_bytes() == _expected(target)
    assert list((dirs.data / "x11").glob("*.tmp")) == []


def test_start_args_exact_and_target(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "VcXsrv" / "vcxsrv.exe")
    busy = {6000 + 10, 6000 + 11}
    started = {"value": False}
    srv, _clock = _server(
        monkeypatch, exe,
        bind_probe=lambda port: True,
        listen_probe=lambda port: port in busy,
        ready_probe=lambda port: port == 6012 and started["value"],
    )

    def spawn_and_start(exe_arg, args, **kwargs):
        started["value"] = True
        calls.append({"args": list(args)})
        return proc

    proc = FakeProc()
    calls: list = []
    monkeypatch.setattr(ex, "spawn_vcxsrv_process", spawn_and_start)
    target = srv.ensure_started(timeout=2.0)
    assert target is not None
    args = calls[0]["args"]
    auth = args[args.index("-auth") + 1]
    assert Path(auth).is_absolute()
    assert args[:10] == [
        str(exe), ":12", "-multiwindow", "-noclipboard", "-wgl",
        "-noreset", "-notrayicon", "-silent-dup-error", "-listen", "tcp",
    ]
    assert "-ac" not in args
    assert args[10] == "-logfile"
    assert args[12] == "-logverbose" and args[13] == "1"
    assert args[-2] == "-auth" and args[-1] == auth
    assert Path(args[11]).name == "vcxsrv-12-a1b2c3d4.log"
    assert target.kind == "tcp" and target.host == "127.0.0.1"
    assert target.port == 6012 and target.cookie == COOKIE
    assert target.display_name == "127.0.0.1:12"
    assert target.xauth_exe.endswith("xauth.exe")
    assert target.xauthority == auth


def test_readiness_timeout_kills_and_waits(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    srv, clock = _server(
        monkeypatch, exe,
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: False,
    )
    proc = FakeProc()
    monkeypatch.setattr(ex, "spawn_vcxsrv_process", lambda *a, **k: proc)
    assert srv.ensure_started(timeout=1.0) is None
    assert proc.kill_calls == 1
    assert proc.wait_calls and proc.wait_calls[0] == ex.STOP_WAIT_SECONDS
    assert list((dirs.data / "x11").glob("Xauthority.*")) == []
    assert srv.status().last_error != "" and srv.status().running is False
    assert clock.sleeps
    assert all(s == ex.READY_POLL_INTERVAL_SECONDS for s in clock.sleeps)


def test_early_exit_retries_then_fails(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    srv, _clock = _server(
        monkeypatch, exe,
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: False,
    )
    procs = [FakeProc(exit_code=1), FakeProc(exit_code=1), FakeProc(exit_code=1)]
    calls: list = []
    it = iter(procs)

    def fake_spawn(exe_arg, args, **kwargs):
        calls.append(list(args))
        return next(it)

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    assert srv.ensure_started(timeout=2.0) is None
    assert len(calls) == 3
    for proc in procs:
        assert proc.kill_calls == 1 and proc.wait_calls
    assert "exited" in srv.status().last_error
    assert list((dirs.data / "x11").glob("Xauthority.*")) == []


def test_first_display_busy_at_launch_uses_second(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    srv, _clock = _server(
        monkeypatch, exe,
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: True,
    )
    first, second = FakeProc(exit_code=1), FakeProc()
    calls: list = []
    it = iter([first, second])

    def fake_spawn(exe_arg, args, **kwargs):
        calls.append(list(args))
        return next(it)

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    target = srv.ensure_started(timeout=2.0)
    assert target is not None and target.port == 6000 + 11
    assert len(calls) == 2
    assert calls[0][1] == ":10" and calls[1][1] == ":11"
    assert first.kill_calls == 1 and first.wait_calls


def test_restart_after_death_uses_new_cookie(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    cookies = iter([b"A" * 16, b"B" * 16])
    monkeypatch.setattr(ex, "_new_cookie", lambda: next(cookies))
    clock = FakeClock()
    state = {"started": False}
    srv = EmbeddedXServer(
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: state["started"],
        auth_probe=lambda port: 0,
        clock=clock, sleep=clock.sleep,
    )
    monkeypatch.setattr(srv, "find_exe", lambda: (exe, "bundled"))
    monkeypatch.setattr(ex, "_new_auth_suffix", lambda: "a1b2c3d4")
    first, second = FakeProc(), FakeProc()
    procs = iter([first, second])

    def fake_spawn(exe_arg, args, **kwargs):
        state["started"] = True
        return next(procs)

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    target1 = srv.ensure_started(timeout=2.0)
    assert target1 is not None and target1.cookie == b"A" * 16
    first._exit_code = 1
    state["started"] = False
    target2 = srv.ensure_started(timeout=2.0)
    assert target2 is not None and target2.cookie == b"B" * 16
    assert first.kill_calls == 0
    assert dirs.unregistered == [first.pid]


def test_failure_cooldown_with_clock(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    clock = FakeClock()
    srv, _c = _server(monkeypatch, exe, clock=clock)

    def boom(exe_arg, args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", boom)
    assert srv.ensure_started(timeout=0.5) is None
    assert srv.status().last_error != ""
    proc = FakeProc()
    state = {"started": False}

    def fake_spawn(exe_arg, args, **kwargs):
        state["started"] = True
        return proc

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    srv._bind_probe = lambda port: True
    srv._listen_probe = lambda port: False
    srv._ready_probe = lambda port: state["started"]
    assert srv.ensure_started(timeout=0.5) is None
    assert state["started"] is False
    clock.advance(ex.FAILURE_COOLDOWN_SECONDS + 1.0)
    assert srv.ensure_started(timeout=2.0) is not None


def test_unregister_on_death(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    state = {"started": False}
    srv, _clock = _server(
        monkeypatch, exe,
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: state["started"],
    )
    proc = FakeProc()

    def fake_spawn(exe_arg, args, **kwargs):
        state["started"] = True
        return proc

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    assert srv.ensure_started(timeout=2.0) is not None
    proc._exit_code = 1
    srv.ensure_started(timeout=2.0)
    assert proc.pid in dirs.unregistered


def test_registry_cmd_has_no_auth(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    state = {"started": False}
    srv, _clock = _server(
        monkeypatch, exe,
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: state["started"],
    )
    proc = FakeProc()

    def fake_spawn(exe_arg, args, **kwargs):
        state["started"] = True
        return proc

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    assert srv.ensure_started(timeout=2.0) is not None
    assert dirs.registered
    assert "-auth" not in dirs.registered[0][1]["cmd"].split()


def test_no_familylocal_for_empty_hostname(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    state = {"started": False}
    srv, _clock = _server(
        monkeypatch, exe,
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: state["started"],
    )
    monkeypatch.setattr(ex.socket, "gethostname", lambda: "")
    proc = FakeProc()

    def fake_spawn(exe_arg, args, **kwargs):
        state["started"] = True
        return proc

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    target = srv.ensure_started(timeout=2.0)
    assert target is not None
    files = list((dirs.data / "x11").glob("Xauthority.*"))
    assert len(files) == 1
    assert files[0].read_bytes() == _auth_bytes(COOKIE, target.port - 6000, "")


def test_stale_sweep_only_dead(dirs, monkeypatch, tmp_path):
    exe = _stub_exe(tmp_path / "vcxsrv.exe")
    x11 = dirs.data / "x11"
    x11.mkdir(parents=True, exist_ok=True)
    (x11 / "Xauthority.1111.dead").write_bytes(b"dead")
    (x11 / "Xauthority.2222.live").write_bytes(b"live")
    state = {"started": False}
    srv, _clock = _server(
        monkeypatch, exe,
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: state["started"],
        pid_alive=lambda pid: pid != 1111,
    )
    proc = FakeProc()

    def fake_spawn(exe_arg, args, **kwargs):
        state["started"] = True
        return proc

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    assert srv.ensure_started(timeout=2.0) is not None
    assert not (x11 / "Xauthority.1111.dead").exists()
    assert (x11 / "Xauthority.2222.live").exists()
