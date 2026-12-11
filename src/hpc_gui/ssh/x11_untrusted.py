"""Untrusted X11 cookie derivation (OpenSSH ``ssh -X`` style).

Derives a restricted cookie from the local X server with ``xauth generate
<display> MIT-MAGIC-COOKIE-1 untrusted timeout 0`` into a fresh temporary
file, then reads it back with ``xauth list`` (unfiltered: the file is fresh). Fail closed: any failure
returns None so the caller never forwards with the trusted cookie.

No wx imports. Cookie values are never logged.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path
from typing import Callable, Mapping

X11_AUTH_PROTOCOL = "MIT-MAGIC-COOKIE-1"
_XAUTH_TIMEOUT_SECONDS = 10.0

RunFn = Callable[..., subprocess.CompletedProcess]


def _default_run(*args, **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(*args, **kwargs)


def _creation_flags() -> int:
    try:
        return int(getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:
        return 0


def _parse_list_output(output: str) -> bytes | None:
    """Return the MIT cookie from ``xauth list`` output of the fresh file.

    The temporary file holds only the cookie just generated, so the host
    column (``host/unix:10``, ``#ffff#...#:10``) is not filtered.
    """
    for line in (output or "").splitlines():
        fields = line.split()
        if len(fields) < 3 or fields[-2] != X11_AUTH_PROTOCOL:
            continue
        try:
            cookie = bytes.fromhex(fields[-1])
        except (ValueError, TypeError):
            continue
        if cookie:
            return cookie
    return None


def derive_untrusted_cookie(
    display: str,
    xauth_exe: str = "xauth",
    xauthority: str | None = None,
    environ: Mapping[str, str] | None = None,
    run: RunFn | None = None,
) -> bytes | None:
    """Derive an untrusted cookie for ``display`` or return None.

    ``xauth_exe`` is ``xauth`` on PATH (POSIX) or ``xauth.exe`` next to the
    running ``vcxsrv.exe`` (Windows). ``xauthority`` overrides the trusted
    file; when None the process environment (POSIX) is inherited.
    """
    display = (display or "").strip()
    if not display:
        return None
    exe = (xauth_exe or "xauth").strip() or "xauth"
    runner = run or _default_run
    base_env: dict[str, str] = dict(os.environ if environ is None else environ)
    if xauthority:
        base_env["XAUTHORITY"] = str(xauthority)
    tmp_path: str | None = None
    try:
        fd, tmp_path = tempfile.mkstemp(prefix="hpc-x11-untrusted-")
        os.close(fd)
        try:
            if os.name == "posix":
                os.chmod(tmp_path, 0o600)
        except Exception:
            pass
        try:
            generate = runner(
                [exe, "-f", tmp_path, "generate", display,
                 X11_AUTH_PROTOCOL, "untrusted", "timeout", "0"],
                capture_output=True,
                text=True,
                timeout=_XAUTH_TIMEOUT_SECONDS,
                env=base_env,
                creationflags=_creation_flags(),
            )
        except Exception:
            return None
        if generate is None or getattr(generate, "returncode", 1) != 0:
            return None
        try:
            listed = runner(
                [exe, "-f", tmp_path, "list"],
                capture_output=True,
                text=True,
                timeout=_XAUTH_TIMEOUT_SECONDS,
                env=base_env,
                creationflags=_creation_flags(),
            )
        except Exception:
            return None
        if listed is None or getattr(listed, "returncode", 1) != 0:
            return None
        try:
            output = getattr(listed, "stdout", "") or ""
        except Exception:
            output = ""
        return _parse_list_output(str(output))
    finally:
        if tmp_path:
            try:
                Path(tmp_path).unlink(missing_ok=True)
            except Exception:
                pass


__all__ = ["derive_untrusted_cookie"]
