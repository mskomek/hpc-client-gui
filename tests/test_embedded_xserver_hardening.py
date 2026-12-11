"""Auth hardening: readback + VcXsrv log check (piece 8)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from hpc_gui.services import embedded_xserver_io as eio  # noqa: E402

pytestmark = pytest.mark.unit


def test_readback_match_first_try(tmp_path):
    target = tmp_path / "Xauthority.1"
    target.write_bytes(b"cookie-bytes")
    assert eio.verify_auth_file_readback(target, b"cookie-bytes") is True


def test_readback_mismatch_until_third_try_succeeds(tmp_path):
    target = tmp_path / "Xauthority.1"
    target.write_bytes(b"stale")
    writes = {"count": 0}

    real_read = Path.read_bytes

    def flaky_read(self):
        if str(self) == str(target):
            writes["count"] += 1
            if writes["count"] < 3:
                return b"stale"
            return b"fresh"
        return real_read(self)

    import pathlib as _pl

    orig = _pl.Path.read_bytes
    _pl.Path.read_bytes = flaky_read  # type: ignore[method-assign]
    try:
        assert (
            eio.verify_auth_file_readback(
                target, b"fresh", sleep=lambda _s: None
            )
            is True
        )
        assert writes["count"] == 3
    finally:
        _pl.Path.read_bytes = orig  # type: ignore[method-assign]


def test_readback_never_matching_fails(tmp_path):
    target = tmp_path / "Xauthority.1"
    target.write_bytes(b"stale")
    now = {"t": 100.0}

    def clock():
        now["t"] += 2.0
        return now["t"]

    assert (
        eio.verify_auth_file_readback(
            target, b"fresh", clock=clock, sleep=lambda _s: None
        )
        is False
    )


def test_log_check_detects_failure_line(tmp_path):
    log = tmp_path / "vcxsrv-12-a1b2c3d4.log"
    log.write_text("startup ok\nFailed to open authorization file \"/x\"\n", encoding="utf-8")
    assert eio.log_indicates_auth_failure(log) is True
    log.write_text("startup ok\nlistening\n", encoding="utf-8")
    assert eio.log_indicates_auth_failure(log) is False
    assert eio.log_indicates_auth_failure(tmp_path / "missing.log") is False


def test_per_display_log_path_and_reset(tmp_path):
    path = eio.per_display_log_path(tmp_path, 12, "a1b2c3d4")
    assert path == tmp_path / "vcxsrv-12-a1b2c3d4.log"
    path.write_text("old", encoding="utf-8")
    eio.reset_display_log(path)
    assert not path.exists()


def test_sweep_old_display_logs_removes_only_vcxsrv_logs(tmp_path):
    keep = tmp_path / "other.log"
    keep.write_text("keep", encoding="utf-8")
    old1 = tmp_path / "vcxsrv-10-deadbeef.log"
    old1.write_text("old", encoding="utf-8")
    old2 = tmp_path / "vcxsrv-11-a1b2c3d4.log"
    old2.write_text("old", encoding="utf-8")
    assert eio.sweep_old_display_logs(tmp_path) == 2
    assert not old1.exists() and not old2.exists()
    assert keep.exists()
    assert eio.sweep_old_display_logs(tmp_path / "missing-dir") == 0


def test_log_failure_kills_and_retries(monkeypatch, tmp_path):
    from hpc_gui.services import embedded_xserver as ex
    from hpc_gui.services.embedded_xserver import EmbeddedXServer

    data_dir = tmp_path / "data"
    logs_dir = tmp_path / "logs"
    monkeypatch.setattr(ex, "app_data_dir", lambda: data_dir)
    monkeypatch.setattr(ex, "app_log_dir", lambda: logs_dir)
    registered, unregistered = [], []
    monkeypatch.setattr(
        ex.process_registry, "register",
        lambda pid, **k: registered.append(pid),
    )
    monkeypatch.setattr(
        ex.process_registry, "unregister", lambda pid: unregistered.append(pid)
    )
    monkeypatch.setattr(ex.socket, "gethostname", lambda: "testhost")
    monkeypatch.setattr(ex, "_new_cookie", lambda: bytes(range(1, 17)))

    exe = tmp_path / "vcxsrv.exe"
    exe.write_bytes(b"stub")

    class _Proc:
        _next = 9000

        def __init__(self):
            type(self)._next += 1
            self.pid = type(self)._next
            self.killed = False

        def poll(self):
            return None

        def terminate(self):
            pass

        def kill(self):
            self.killed = True

        def wait(self, timeout=None):
            return 0

    first, second = _Proc(), _Proc()
    it = iter([first, second])

    def fake_spawn(exe_arg, full_args, log_path=None, **kw):
        proc = next(it)
        # First attempt's VcXsrv log reports the lazy auth-file failure.
        if proc is first:
            Path(str(log_path)).parent.mkdir(parents=True, exist_ok=True)
            Path(str(log_path)).write_text(
                "Failed to open authorization file", encoding="utf-8"
            )
        else:
            Path(str(log_path)).parent.mkdir(parents=True, exist_ok=True)
            Path(str(log_path)).write_text("listening", encoding="utf-8")
        return proc

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    srv = EmbeddedXServer(
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: True,
        auth_probe=lambda port: 0,
    )
    monkeypatch.setattr(srv, "find_exe", lambda: (exe, "bundled"))
    target = srv.ensure_started(timeout=0.5)
    assert target is not None
    assert first.killed is True
    assert first.pid in unregistered
    assert target.port == 6000 + 11


def test_per_attempt_log_shares_auth_suffix_and_sweeps_old(monkeypatch, tmp_path):
    from hpc_gui.services import embedded_xserver as ex
    from hpc_gui.services.embedded_xserver import EmbeddedXServer

    data_dir = tmp_path / "data"
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    stale = logs_dir / "vcxsrv-10-deadbeef.log"
    stale.write_text("stale", encoding="utf-8")
    monkeypatch.setattr(ex, "app_data_dir", lambda: data_dir)
    monkeypatch.setattr(ex, "app_log_dir", lambda: logs_dir)
    monkeypatch.setattr(
        ex.process_registry, "register", lambda pid, **k: None
    )
    monkeypatch.setattr(ex.process_registry, "unregister", lambda pid: None)
    monkeypatch.setattr(ex.socket, "gethostname", lambda: "testhost")
    monkeypatch.setattr(ex, "_new_cookie", lambda: bytes(range(1, 17)))
    monkeypatch.setattr(ex, "_new_auth_suffix", lambda: "a1b2c3d4")

    exe = tmp_path / "vcxsrv.exe"
    exe.write_bytes(b"stub")

    class _Proc:
        _next = 9100

        def __init__(self):
            type(self)._next += 1
            self.pid = type(self)._next

        def poll(self):
            return None

        def terminate(self):
            pass

        def kill(self):
            pass

        def wait(self, timeout=None):
            return 0

    seen = {}

    def fake_spawn(exe_arg, full_args, log_path=None, **kw):
        seen["args"] = list(full_args)
        seen["log_path"] = str(log_path)
        Path(str(log_path)).parent.mkdir(parents=True, exist_ok=True)
        Path(str(log_path)).write_text("listening", encoding="utf-8")
        return _Proc()

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    srv = EmbeddedXServer(
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: True,
        auth_probe=lambda port: 0,
    )
    monkeypatch.setattr(srv, "find_exe", lambda: (exe, "bundled"))
    target = srv.ensure_started(timeout=0.5)
    assert target is not None
    assert not stale.exists()
    args = seen["args"]
    assert args[args.index("-auth") + 1].endswith(".a1b2c3d4")
    assert seen["log_path"].endswith("vcxsrv-10-a1b2c3d4.log")
