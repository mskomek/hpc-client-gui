"""Launch support for the embedded X server: discovery, display, auth bytes.

Everything is mocked: ``sys.frozen``/``_MEIPASS``, ``sys.executable``,
the repo root and the installed-server lookup. No disk outside ``tmp_path``.
No real processes, sockets or sleeps.
"""

from __future__ import annotations

import os
import struct
import subprocess
import sys
from pathlib import Path

import pytest

from hpc_gui.services import embedded_xserver_launch as exl

pytestmark = pytest.mark.unit

COOKIE = bytes(range(1, 17))


@pytest.fixture
def clean_discovery(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    if getattr(sys, "_MEIPASS", None) is not None:
        monkeypatch.delattr(sys, "_MEIPASS", raising=False)
    monkeypatch.setattr(
        sys, "executable", str(tmp_path / "bin" / "python.exe"),
        raising=False,
    )
    monkeypatch.setattr(exl, "_repo_root", lambda: tmp_path / "repo")
    monkeypatch.setattr(
        exl.xserver_manager, "vcxsrv_executable_path", lambda: None
    )
    return tmp_path


def _stub_exe(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"stub")
    return path


def _expected_auth(cookie: bytes, display: int, host: str) -> bytes:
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


def test_bundled_beats_installed(clean_discovery, monkeypatch):
    bundled = _stub_exe(
        clean_discovery / "repo" / "third_party" / "vcxsrv" / "vcxsrv.exe"
    )
    installed = _stub_exe(clean_discovery / "installed" / "vcxsrv.exe")
    monkeypatch.setattr(
        exl.xserver_manager, "vcxsrv_executable_path", lambda: installed
    )
    assert exl.find_vcxsrv_with_source() == (bundled, "bundled")
    assert exl.find_vcxsrv() == bundled


def test_frozen_meipass_path(clean_discovery, monkeypatch):
    meipass = clean_discovery / "meipass"
    bundled = _stub_exe(meipass / "third_party" / "vcxsrv" / "vcxsrv.exe")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)
    assert exl.find_vcxsrv_with_source() == (bundled, "bundled")


def test_frozen_next_to_executable(clean_discovery, monkeypatch):
    exe_dir = Path(sys.executable).parent
    bundled = _stub_exe(exe_dir / "third_party" / "vcxsrv" / "vcxsrv.exe")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert exl.find_vcxsrv_with_source() == (bundled, "bundled")


def test_source_run_ignores_exe_dir_stray(clean_discovery, monkeypatch):
    exe_dir = Path(sys.executable).parent
    _stub_exe(exe_dir / "third_party" / "vcxsrv" / "vcxsrv.exe")
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    assert exl.find_vcxsrv_with_source() == (None, None)


def test_source_tree_path(clean_discovery):
    bundled = _stub_exe(
        clean_discovery / "repo" / "third_party" / "vcxsrv" / "vcxsrv.exe"
    )
    assert exl.find_vcxsrv_with_source() == (bundled, "bundled")


def test_installed_fallback(clean_discovery, monkeypatch):
    installed = _stub_exe(clean_discovery / "installed" / "vcxsrv.exe")
    monkeypatch.setattr(
        exl.xserver_manager, "vcxsrv_executable_path", lambda: installed
    )
    assert exl.find_vcxsrv_with_source() == (installed, "installed")
    assert exl.find_vcxsrv() == installed


def test_installed_missing_is_ignored(clean_discovery, monkeypatch):
    missing = clean_discovery / "installed" / "vcxsrv.exe"
    monkeypatch.setattr(
        exl.xserver_manager, "vcxsrv_executable_path", lambda: missing
    )
    assert exl.find_vcxsrv_with_source() == (None, None)
    assert exl.find_vcxsrv() is None


def test_no_executable_at_all(clean_discovery):
    assert exl.find_vcxsrv_with_source() == (None, None)
    assert exl.find_vcxsrv() is None


def test_pick_skips_busy_and_never_zero():
    busy = {6000 + n for n in range(0, 12)}
    display = exl.pick_display(
        bind_probe=lambda port: True,
        listen_probe=lambda port: port in busy,
    )
    assert display == 12


def test_pick_none_when_full():
    assert exl.pick_display(bind_probe=lambda port: False) is None
    assert exl.pick_display(
        bind_probe=lambda port: True, listen_probe=lambda port: True
    ) is None


def test_listen_exception_means_busy():
    calls: list[int] = []

    def listen(port: int) -> bool:
        calls.append(port)
        raise RuntimeError("probe blew up")

    display, reason = exl._pick_display_with_reason(
        bind_probe=lambda port: True, listen_probe=listen
    )
    assert display is None and "no free" in reason
    assert calls and calls[0] == 6000 + exl.FIRST_DISPLAY_NUMBER


def test_pick_exclude_skips_tried():
    display = exl.pick_display(
        bind_probe=lambda port: True,
        listen_probe=lambda port: False,
        exclude={10, 11, 12},
    )
    assert display == 13


def test_build_xauthority_bytes_match_hand_built():
    assert exl.build_xauthority_bytes(COOKIE, 10, "testhost") == (
        _expected_auth(COOKIE, 10, "testhost")
    )


def test_no_familylocal_for_empty_hostname():
    data = exl.build_xauthority_bytes(COOKIE, 10, "")
    assert data == _expected_auth(COOKIE, 10, "")
    assert len(data) == 2 * (2 + 4 + 2 + 2 + 2 + 18 + 2 + 16)


def test_non_ascii_hostname_skips_local_entry():
    data = exl.build_xauthority_bytes(COOKIE, 10, "täst")
    assert data == _expected_auth(COOKIE, 10, "")


def test_write_xauthority_file_is_atomic(tmp_path, monkeypatch):
    target = tmp_path / "x11" / "Xauthority.1234"
    replaced = []
    real_replace = os.replace

    def spy_replace(src, dst, *args, **kwargs):
        replaced.append((str(src), str(dst)))
        assert Path(src).parent == Path(dst).parent
        return real_replace(src, dst, *args, **kwargs)

    monkeypatch.setattr(os, "replace", spy_replace)
    exl.write_xauthority_file(target, b"secret-bytes")
    assert target.read_bytes() == b"secret-bytes"
    assert any(dst == str(target) for _, dst in replaced)
    assert list(target.parent.glob("*.tmp")) == []
    if os.name == "posix":
        assert (target.stat().st_mode & 0o777) == 0o600


def test_kill_and_reap_calls_wait():
    class Proc:
        def __init__(self) -> None:
            self.kill_calls = 0
            self.wait_calls: list = []

        def kill(self) -> None:
            self.kill_calls += 1

        def wait(self, timeout=None):
            self.wait_calls.append(timeout)
            return 0

    proc = Proc()
    exl.kill_and_reap(proc, timeout=2.0)  # type: ignore[arg-type]
    assert proc.kill_calls == 1 and proc.wait_calls == [2.0]


def test_terminate_and_reap_hung_returns_false():
    class Proc:
        def __init__(self) -> None:
            self.terminate_calls = 0
            self.kill_calls = 0

        def terminate(self) -> None:
            self.terminate_calls += 1

        def kill(self) -> None:
            self.kill_calls += 1

        def wait(self, timeout=None):
            raise subprocess.TimeoutExpired("vcxsrv", timeout)

    proc = Proc()
    assert exl.terminate_and_reap(proc, timeout=2.0) is False  # type: ignore[arg-type]
    assert proc.terminate_calls == 1 and proc.kill_calls == 1


def test_sweep_deletes_only_dead(tmp_path):
    x11 = tmp_path / "x11"
    x11.mkdir(parents=True)
    (x11 / "Xauthority.1111.aaaa").write_bytes(b"dead1")
    (x11 / "Xauthority.2222.bbbb").write_bytes(b"live")
    (x11 / "Xauthority.3333").write_bytes(b"dead2")
    (x11 / "notes.txt").write_bytes(b"keep")
    alive = {2222: True, 1111: False, 3333: False, 9999: True}
    removed = exl.sweep_stale_auth_files(
        x11, own_pid=9999, pid_alive=lambda pid: alive.get(pid, True)
    )
    assert removed == 2
    assert (x11 / "Xauthority.2222.bbbb").exists()
    assert (x11 / "notes.txt").exists()
    assert not (x11 / "Xauthority.1111.aaaa").exists()
    assert not (x11 / "Xauthority.3333").exists()


def test_sweep_keeps_own_pid_and_bad_names(tmp_path):
    import os as _os

    x11 = tmp_path / "x11"
    x11.mkdir(parents=True)
    own = _os.getpid()
    (x11 / f"Xauthority.{own}.zzzz").write_bytes(b"mine")
    (x11 / "Xauthority.nopid").write_bytes(b"keep")
    removed = exl.sweep_stale_auth_files(
        x11, own_pid=own, pid_alive=lambda pid: False
    )
    assert removed == 0
    assert (x11 / f"Xauthority.{own}.zzzz").exists()
