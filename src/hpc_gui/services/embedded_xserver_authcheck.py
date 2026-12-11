"""Fail-closed empty-auth self-check for the embedded VcXsrv server.

Sends an X11 connection-setup request with no auth data and classifies
the first reply byte. Kept separate so ``embedded_xserver.py`` stays
under the file-size limit.
"""

from __future__ import annotations

import socket
from pathlib import Path
from typing import Callable

from hpc_gui.services.embedded_xserver_launch import (
    LOOPBACK_HOST,
    _remove_quietly,
    kill_and_reap,
)

__all__ = [
    "AUTH_PROBE_TIMEOUT_SECONDS",
    "UNAUTH_SETUP_REQUEST",
    "auth_selfcheck_reason",
    "enforce_auth_selfcheck",
    "probe_unauthenticated_setup",
    "run_auth_selfcheck",
]

# Empty-auth X11 setup (little-endian): 'l', unused, major 11, minor 0,
# name length 0, data length 0, 2 pad bytes (12 bytes total).
UNAUTH_SETUP_REQUEST = b"l\x00\x0b\x00\x00\x00\x00\x00\x00\x00\x00\x00"
# The probe is often the server's first client (always with clipboard sharing
# off). VcXsrv then reads the auth file and runs xkbcomp twice before it
# answers, which took over 2 s on a real Windows 11 desktop. A longer wait
# does not weaken the check: only a refusal byte (0 or 2) passes.
AUTH_PROBE_TIMEOUT_SECONDS = 10.0

AuthProbe = Callable[[int], "int | None"]


def probe_unauthenticated_setup(
    port: int,
    host: str = LOOPBACK_HOST,
    timeout: float = AUTH_PROBE_TIMEOUT_SECONDS,
) -> int | None:
    """Send empty-auth setup; first reply byte or None when unverifiable."""
    sock = None
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
        try:
            sock.settimeout(timeout)
        except Exception:
            pass
        try:
            sock.sendall(UNAUTH_SETUP_REQUEST)
        except Exception:
            return None
        try:
            data = sock.recv(1)
        except Exception:
            return None
        if not data:
            return None
        return int(data[0])
    except Exception:
        return None
    finally:
        try:
            if sock is not None:
                sock.close()
        except Exception:
            pass


def auth_selfcheck_reason(first: int | None) -> str | None:
    """Classify probe byte; None means auth was enforced."""
    if first in (0, 2):
        return None
    if first == 1:
        return (
            "The X server accepted a connection without the cookie; "
            "it was stopped for safety."
        )
    return "The X server could not be verified; it was stopped for safety."


def run_auth_selfcheck(port: int, probe: AuthProbe | None = None) -> str | None:
    """Run the probe; return None when the server enforced auth."""
    fn = probe if probe is not None else probe_unauthenticated_setup
    try:
        first = fn(port)
    except Exception:
        first = None
    return auth_selfcheck_reason(first)


def enforce_auth_selfcheck(
    port: int,
    probe: AuthProbe | None,
    proc,
    auth_path: Path | None,
    kill_timeout: float = 2.0,
) -> str | None:
    """Fail closed; kill/unregister/remove on failure, else None."""
    reason = run_auth_selfcheck(port, probe)
    if reason is None:
        return None
    try:
        kill_and_reap(proc, kill_timeout)
    except Exception:
        pass
    try:
        pid = int(getattr(proc, "pid", -1))
    except Exception:
        pid = None
    if pid is not None:
        try:
            from hpc_gui.services import process_registry as _registry

            try:
                _registry.unregister(pid)
            except Exception:
                pass
        except Exception:
            pass
    _remove_quietly(auth_path)
    return reason
