"""Launch support for the embedded VcXsrv X server (piece 2).

Discovery (bundled first, then installed), free-display choice and the
app-owned Xauthority file. No process is started here and no wx is used;
:mod:`embedded_xserver` owns the process lifecycle.
"""

from __future__ import annotations

import os
import secrets
import socket
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

from hpc_gui.services import xserver_manager
from hpc_gui.services.hidden_comspec import vcxsrv_environment

__all__ = [
    "AUTH_DIRNAME",
    "AUTH_PROTOCOL_NAME",
    "BASE_PORT",
    "COOKIE_BYTES",
    "DEFAULT_X11_SHARE_CLIPBOARD",
    "FAILURE_COOLDOWN_SECONDS",
    "FAMILY_INTERNET",
    "FAMILY_LOCAL",
    "FAMILY_WILD",
    "FIRST_DISPLAY_NUMBER",
    "LAST_DISPLAY_NUMBER",
    "LOG_FILENAME",
    "LOOPBACK_HOST",
    "MAX_START_ATTEMPTS",
    "REGISTRY_KIND",
    "_new_auth_suffix",
    "auth_pid_from_name",
    "base_vcxsrv_args",
    "build_xauthority_bytes",
    "can_bind_all_interfaces",
    "default_pid_alive",
    "find_vcxsrv",
    "find_vcxsrv_with_source",
    "get_x11_share_clipboard",
    "is_loopback_listening",
    "kill_and_reap",
    "pick_display",
    "spawn_vcxsrv_process",
    "sweep_stale_auth_files",
    "terminate_and_reap",
    "wait_for_port",
    "write_xauthority_file",
]

FIRST_DISPLAY_NUMBER = 10
LAST_DISPLAY_NUMBER = 63
BASE_PORT = 6000
FAILURE_COOLDOWN_SECONDS = 10.0
MAX_START_ATTEMPTS = 3
AUTH_DIRNAME = "x11"
LOG_FILENAME = "vcxsrv_embedded.log"
REGISTRY_KIND = "vcxsrv_embedded"
LOOPBACK_HOST = "127.0.0.1"
AUTH_PROTOCOL_NAME = b"MIT-MAGIC-COOKIE-1"
COOKIE_BYTES = 16
# Off by default: untrusted X11 clients can still read a shared Windows
# clipboard (measured with real VcXsrv in the Windows11 VM, 2026-12-11).
DEFAULT_X11_SHARE_CLIPBOARD = False
FAMILY_LOCAL = 256
FAMILY_INTERNET = 0
FAMILY_WILD = 65535

BindProbe = Callable[[int], bool]
ListenProbe = Callable[[int], bool]


def _repo_root() -> Path:
    """Repo root derived from this file (``src/hpc_gui/services/...``)."""
    return Path(__file__).resolve().parents[3]


def _bundled_candidates() -> list[Path]:
    """Bundled ``vcxsrv.exe`` locations, best first."""
    candidates: list[Path] = []
    frozen = bool(getattr(sys, "frozen", False))
    if frozen and getattr(sys, "_MEIPASS", None):
        meipass = Path(getattr(sys, "_MEIPASS"))
        candidates.append(meipass / "third_party" / "vcxsrv" / "vcxsrv.exe")
    if frozen:
        try:
            exe_dir = Path(sys.executable).parent
            candidates.append(exe_dir / "third_party" / "vcxsrv" / "vcxsrv.exe")
        except Exception:
            pass
    try:
        candidates.append(_repo_root() / "third_party" / "vcxsrv" / "vcxsrv.exe")
    except Exception:
        pass
    return candidates


def find_vcxsrv_with_source() -> tuple[Path | None, str | None]:
    """Return ``(exe, source)`` with source ``bundled``/``installed``/None."""
    for candidate in _bundled_candidates():
        try:
            if candidate.is_file():
                return candidate, "bundled"
        except Exception:
            continue
    try:
        installed = xserver_manager.vcxsrv_executable_path()
    except Exception:
        installed = None
    if installed is not None:
        try:
            if Path(installed).is_file():
                return Path(installed), "installed"
        except Exception:
            pass
        return None, None
    return None, None


def find_vcxsrv() -> Path | None:
    """Return the VcXsrv executable to use, bundled first, else None."""
    path, _source = find_vcxsrv_with_source()
    return path


def can_bind_all_interfaces(port: int) -> bool:
    """Return True when ``port`` can be bound on 0.0.0.0 right now."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("0.0.0.0", port))
        return True
    except OSError:
        return False
    finally:
        try:
            sock.close()
        except Exception:
            pass


def is_loopback_listening(port: int, host: str = LOOPBACK_HOST) -> bool:
    """Return True when something accepts TCP on ``host:port``."""
    try:
        with socket.create_connection((host, port), timeout=0.25):
            return True
    except OSError:
        return False


def _pick_display_with_reason(
    bind_probe: BindProbe | None = None,
    listen_probe: ListenProbe | None = None,
    exclude: set[int] | None = None,
) -> tuple[int | None, str]:
    bind = bind_probe or can_bind_all_interfaces
    listening = listen_probe or is_loopback_listening
    blocked = exclude or set()
    for number in range(FIRST_DISPLAY_NUMBER, LAST_DISPLAY_NUMBER + 1):
        if number in blocked:
            continue
        port = BASE_PORT + number
        try:
            if not bind(port):
                continue
        except Exception:
            continue
        try:
            busy = bool(listening(port))
        except Exception:
            busy = True
        if busy:
            continue
        return number, ""
    reason = f"no free X display (tried :{FIRST_DISPLAY_NUMBER}-:{LAST_DISPLAY_NUMBER})"
    return None, reason


def pick_display(
    bind_probe: BindProbe | None = None,
    listen_probe: ListenProbe | None = None,
    exclude: set[int] | None = None,
) -> int | None:
    """First free display number in 10..63, never ``:0``; None when full."""
    display, _reason = _pick_display_with_reason(bind_probe, listen_probe, exclude)
    return display


def _new_auth_suffix() -> str:
    """Unique suffix for one server start (8 random hex chars)."""
    return secrets.token_hex(8)


def _new_cookie() -> bytes:
    return secrets.token_bytes(COOKIE_BYTES)


def build_xauthority_bytes(
    cookie: bytes, display_number: int, hostname: str
) -> bytes:
    """Xauthority file content for one display (big-endian X11 format)."""
    display = str(display_number).encode("ascii")
    try:
        loopback = socket.inet_aton(LOOPBACK_HOST)
    except OSError:
        loopback = bytes([127, 0, 0, 1])
    entries: list[tuple[int, bytes]] = []
    if hostname:
        try:
            host = hostname.encode("ascii")
        except (UnicodeEncodeError, ValueError):
            host = b""
        if host:
            entries.append((FAMILY_LOCAL, host))
    entries.append((FAMILY_INTERNET, loopback))
    entries.append((FAMILY_WILD, b""))
    out = bytearray()
    for family, address in entries:
        out += struct.pack(">H", family)
        out += struct.pack(">H", len(address)) + address
        out += struct.pack(">H", len(display)) + display
        out += struct.pack(">H", len(AUTH_PROTOCOL_NAME)) + AUTH_PROTOCOL_NAME
        out += struct.pack(">H", len(cookie)) + cookie
    return bytes(out)


def write_xauthority_file(path: Path, data: bytes) -> None:
    """Write ``data`` atomically with mode 0600 where the OS supports it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=path.name + ".", suffix=".tmp", dir=str(path.parent)
    )
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(temporary_name, path)
        if os.name == "posix":
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
    except BaseException:
        try:
            os.unlink(temporary_name)
        except OSError:
            pass
        raise


def _remove_quietly(path: Path | None) -> None:
    if path is None:
        return
    try:
        Path(path).unlink(missing_ok=True)
    except Exception:
        pass


def kill_and_reap(proc: subprocess.Popen, timeout: float = 2.0) -> None:
    """Kill then always wait with a timeout so no handle/zombie leaks."""
    try:
        proc.kill()
    except Exception:
        pass
    try:
        proc.wait(timeout=timeout)
    except Exception:
        pass


def auth_pid_from_name(name: str) -> int | None:
    """Pid embedded in ``Xauthority.<pid>[.<suffix>]``, else None."""
    try:
        parts = name.split(".")
        if len(parts) < 2:
            return None
        return int(parts[1])
    except (ValueError, IndexError):
        return None


def sweep_stale_auth_files(
    x11_dir: Path, own_pid: int, pid_alive: Callable[[int], bool]
) -> int:
    """Delete ``Xauthority.*`` files whose embedded pid is dead.

    Returns the removed count. Best effort; unknown pids are kept.
    """
    try:
        files = list(x11_dir.glob("Xauthority.*"))
    except Exception:
        return 0
    removed = 0
    for path in files:
        pid = auth_pid_from_name(path.name)
        if pid is None or pid == own_pid:
            continue
        try:
            alive = bool(pid_alive(pid))
        except Exception:
            continue
        if not alive:
            try:
                path.unlink(missing_ok=True)
                removed += 1
            except Exception:
                pass
    return removed


def base_vcxsrv_args(
    exe: Path, display: int, share_clipboard: bool = DEFAULT_X11_SHARE_CLIPBOARD
) -> list[str]:
    """VcXsrv argv without the ``-auth <path>`` tail (never logged)."""
    clipboard_flag = "-clipboard" if share_clipboard else "-noclipboard"
    return [
        str(exe),
        f":{display}",
        "-multiwindow",
        clipboard_flag,
        "-wgl",
        "-noreset",
        "-notrayicon",
        # No modal error dialog (e.g. a display taken by another instance):
        # the error goes to the log and the caller tries the next display.
        "-silent-dup-error",
        "-listen",
        "tcp",
    ]


def get_x11_share_clipboard(
    settings: dict | None = None,
    default: bool = DEFAULT_X11_SHARE_CLIPBOARD,
) -> bool:
    """App-level clipboard sharing flag (Settings connection group).

    Reads ``x11_share_clipboard`` from ``config.json`` settings; unknown or
    missing values fall back to ``DEFAULT_X11_SHARE_CLIPBOARD``. Never raises.
    """
    if settings is None:
        try:
            from hpc_gui.config.storage import load_settings as _load

            settings = _load()
        except Exception:
            return bool(default)
    try:
        value = (settings or {}).get("x11_share_clipboard", default)
    except Exception:
        return bool(default)
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"1", "true", "yes", "on"}:
            return True
        if lowered in {"0", "false", "no", "off"}:
            return False
    if isinstance(value, (int, float)):
        return bool(value)
    return bool(default)


def default_pid_alive(pid: int) -> bool:
    """Best-effort liveness: False only on confirmed absence."""
    try:
        from hpc_gui.services import process_registry as _registry
    except Exception:
        return True
    try:
        return _registry._pid_exists(pid) is not False
    except Exception:
        return True


def terminate_and_reap(proc: subprocess.Popen, timeout: float = 2.0) -> bool:
    """Terminate, wait, kill, wait. True when the process exited."""
    try:
        proc.terminate()
    except Exception:
        pass
    try:
        proc.wait(timeout=timeout)
        return True
    except Exception:
        pass
    try:
        proc.kill()
    except Exception:
        pass
    try:
        proc.wait(timeout=timeout)
        return True
    except Exception:
        return False


def spawn_vcxsrv_process(
    exe: Path, full_args: list[str], log_path: Path
) -> subprocess.Popen:
    """Start VcXsrv with stdout/stderr appended to ``log_path``."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_file = open(log_path, "ab")
    try:
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0
        )
        return subprocess.Popen(
            full_args,
            cwd=str(exe.parent),
            stdin=subprocess.DEVNULL,
            stdout=log_file,
            stderr=log_file,
            creationflags=creationflags,
            env=vcxsrv_environment(),
        )
    finally:
        try:
            log_file.close()
        except Exception:
            pass


def wait_for_port(
    proc: subprocess.Popen,
    port: int,
    is_ready: Callable[[int], bool],
    now: Callable[[], float],
    sleep: Callable[[float], None],
    deadline: float,
    should_stop: Callable[[], bool],
    poll_interval: float = 0.2,
) -> tuple[bool, bool, bool]:
    """Wait for ``port`` to accept. Returns (ready, exited, stopped)."""
    while True:
        if should_stop():
            return False, False, True
        try:
            exited = proc.poll() is not None
        except Exception:
            exited = True
        if exited:
            return False, True, False
        try:
            if bool(is_ready(port)):
                return True, False, False
        except Exception:
            pass
        try:
            if now() >= deadline:
                return False, False, False
        except Exception:
            return False, False, False
        try:
            sleep(poll_interval)
        except Exception:
            pass
