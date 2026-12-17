"""VcXsrv clipboard flag + share-mode restart (piece 8)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from hpc_gui.services import embedded_xserver_launch as exl  # noqa: E402

pytestmark = pytest.mark.unit


def test_base_args_with_clipboard(tmp_path):
    exe = tmp_path / "vcxsrv.exe"
    assert "-clipboard" in exl.base_vcxsrv_args(exe, 12, share_clipboard=True)
    assert "-noclipboard" not in exl.base_vcxsrv_args(exe, 12, share_clipboard=True)


def test_base_args_without_clipboard(tmp_path):
    exe = tmp_path / "vcxsrv.exe"
    assert "-noclipboard" in exl.base_vcxsrv_args(exe, 12, share_clipboard=False)
    assert "-clipboard" not in exl.base_vcxsrv_args(exe, 12, share_clipboard=False)


def test_base_args_default_is_not_shared(tmp_path):
    exe = tmp_path / "vcxsrv.exe"
    assert "-noclipboard" in exl.base_vcxsrv_args(exe, 12)
    assert "-clipboard" not in exl.base_vcxsrv_args(exe, 12)
    assert exl.DEFAULT_X11_SHARE_CLIPBOARD is False


def test_get_share_clipboard_default_false():
    assert exl.get_x11_share_clipboard({}) is False
    assert exl.get_x11_share_clipboard({"x11_share_clipboard": False}) is False
    assert exl.get_x11_share_clipboard({"x11_share_clipboard": True}) is True
    assert exl.get_x11_share_clipboard({"x11_share_clipboard": "off"}) is False
    assert exl.get_x11_share_clipboard(None) is False


def test_restart_on_setting_change_when_idle(monkeypatch, tmp_path):
    from hpc_gui.services import embedded_xserver as ex
    from hpc_gui.services.embedded_xserver import EmbeddedXServer

    data_dir = tmp_path / "data"
    logs_dir = tmp_path / "logs"
    monkeypatch.setattr(ex, "app_data_dir", lambda: data_dir)
    monkeypatch.setattr(ex, "app_log_dir", lambda: logs_dir)
    monkeypatch.setattr(
        ex.process_registry, "register", lambda pid, **k: None
    )
    monkeypatch.setattr(ex.process_registry, "unregister", lambda pid: None)
    monkeypatch.setattr(ex.socket, "gethostname", lambda: "testhost")
    monkeypatch.setattr(ex, "_new_cookie", lambda: bytes(range(1, 17)))

    exe = tmp_path / "vcxsrv.exe"
    exe.write_bytes(b"stub")

    class _Proc:
        _next = 7000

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

    procs = [_Proc(), _Proc()]
    it = iter(procs)

    def fake_spawn(exe_arg, full_args, log_path=None, **kw):
        return next(it)

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    mode = {"share": True}
    srv = EmbeddedXServer(
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: True,
        auth_probe=lambda port: 0,
        share_clipboard_reader=lambda: mode["share"],
    )
    monkeypatch.setattr(srv, "find_exe", lambda: (exe, "bundled"))
    first = srv.ensure_started(timeout=0.5)
    assert first is not None
    assert srv._share_clipboard is True
    mode["share"] = False
    second = srv.ensure_started(timeout=0.5)
    assert second is not None
    assert second is not first
    assert srv._share_clipboard is False


def test_keep_running_mode_when_forwarder_active(monkeypatch, tmp_path):
    from hpc_gui.services import embedded_xserver as ex
    from hpc_gui.services.embedded_xserver import EmbeddedXServer

    data_dir = tmp_path / "data"
    logs_dir = tmp_path / "logs"
    monkeypatch.setattr(ex, "app_data_dir", lambda: data_dir)
    monkeypatch.setattr(ex, "app_log_dir", lambda: logs_dir)
    monkeypatch.setattr(
        ex.process_registry, "register", lambda pid, **k: None
    )
    monkeypatch.setattr(ex.process_registry, "unregister", lambda pid: None)
    monkeypatch.setattr(ex.socket, "gethostname", lambda: "testhost")
    monkeypatch.setattr(ex, "_new_cookie", lambda: bytes(range(1, 17)))

    exe = tmp_path / "vcxsrv.exe"
    exe.write_bytes(b"stub")

    class _Proc:
        _next = 8000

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

    spawned = []

    def fake_spawn(exe_arg, full_args, log_path=None, **kw):
        proc = _Proc()
        spawned.append(list(full_args))
        return proc

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    mode = {"share": True}
    srv = EmbeddedXServer(
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: True,
        auth_probe=lambda port: 0,
        share_clipboard_reader=lambda: mode["share"],
        has_active_forwarders=lambda: True,
    )
    monkeypatch.setattr(srv, "find_exe", lambda: (exe, "bundled"))
    first = srv.ensure_started(timeout=0.5)
    assert first is not None
    mode["share"] = False
    second = srv.ensure_started(timeout=0.5)
    assert second is first
    assert len(spawned) == 1


def test_forwarder_registry_counts_live_forwarders():
    from hpc_gui.ssh import x11_forwarding as fwd

    assert fwd.active_forwarder_count() >= 0
    before = fwd.active_forwarder_count()
    first = fwd.X11Forwarder(lambda: None)
    second = fwd.X11Forwarder(lambda: None)
    assert fwd.active_forwarder_count() == before + 2
    first.close()
    assert fwd.active_forwarder_count() == before + 1
    second.close()
    assert fwd.active_forwarder_count() == before
    second.close()
    assert fwd.active_forwarder_count() == before


def test_get_embedded_xserver_wires_forwarder_guard(monkeypatch):
    from hpc_gui.services import embedded_xserver as ex
    from hpc_gui.ssh import x11_forwarding as fwd

    created = {}

    class _ProbeServer(ex.EmbeddedXServer):
        def __init__(self, **kwargs):
            created.update(kwargs)
            super().__init__(**kwargs)

    monkeypatch.setattr(ex, "EmbeddedXServer", _ProbeServer)
    monkeypatch.setattr(ex, "_instance", None)
    server = ex.get_embedded_xserver()
    assert "has_active_forwarders" in created
    assert callable(created["has_active_forwarders"])
    assert created["has_active_forwarders"]() is False
    guard = fwd.X11Forwarder(lambda: None)
    try:
        assert created["has_active_forwarders"]() is True
    finally:
        guard.close()
    assert created["has_active_forwarders"]() is False
    monkeypatch.setattr(ex, "_instance", server)


def test_unknown_clipboard_mode_restarts_when_idle(monkeypatch, tmp_path):
    from hpc_gui.services import embedded_xserver as ex
    from hpc_gui.services.embedded_xserver import EmbeddedXServer

    data_dir = tmp_path / "data"
    logs_dir = tmp_path / "logs"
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
        _next = 9500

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

    spawned = []

    def fake_spawn(exe_arg, full_args, log_path=None, **kw):
        proc = _Proc()
        spawned.append(list(full_args))
        return proc

    monkeypatch.setattr(ex, "spawn_vcxsrv_process", fake_spawn)
    srv = EmbeddedXServer(
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: True,
        auth_probe=lambda port: 0,
        share_clipboard_reader=lambda: True,
    )
    monkeypatch.setattr(srv, "find_exe", lambda: (exe, "bundled"))
    first = srv.ensure_started(timeout=0.5)
    assert first is not None
    assert srv._share_clipboard is True
    # Simulate an older run where the mode was never recorded.
    with srv._state:
        srv._share_clipboard = None
    second = srv.ensure_started(timeout=0.5)
    assert second is not None
    assert second is not first
    assert srv._share_clipboard is True
    assert len(spawned) == 2


def test_stop_resets_share_clipboard(monkeypatch, tmp_path):
    from hpc_gui.services import embedded_xserver as ex
    from hpc_gui.services.embedded_xserver import EmbeddedXServer

    data_dir = tmp_path / "data"
    logs_dir = tmp_path / "logs"
    monkeypatch.setattr(ex, "app_data_dir", lambda: data_dir)
    monkeypatch.setattr(ex, "app_log_dir", lambda: logs_dir)
    monkeypatch.setattr(
        ex.process_registry, "register", lambda pid, **k: None
    )
    monkeypatch.setattr(ex.process_registry, "unregister", lambda pid: None)
    monkeypatch.setattr(ex.socket, "gethostname", lambda: "testhost")
    monkeypatch.setattr(ex, "_new_cookie", lambda: bytes(range(1, 17)))

    exe = tmp_path / "vcxsrv.exe"
    exe.write_bytes(b"stub")

    class _Proc:
        _next = 9600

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

    monkeypatch.setattr(
        ex, "spawn_vcxsrv_process", lambda *a, **k: _Proc()
    )
    srv = EmbeddedXServer(
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        ready_probe=lambda port: True,
        auth_probe=lambda port: 0,
        share_clipboard_reader=lambda: False,
    )
    monkeypatch.setattr(srv, "find_exe", lambda: (exe, "bundled"))
    assert srv.ensure_started(timeout=0.5) is not None
    assert srv._share_clipboard is False
    srv.stop()
    assert srv._share_clipboard is None
