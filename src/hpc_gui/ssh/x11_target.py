"""Local X server target resolution for SSH X11 forwarding.

No wx imports; safe to use from any thread. POSIX (Linux/macOS) targets come
from ``$DISPLAY`` and the real cookie comes from ``xauth list``. Windows has
no ``DISPLAY`` target; piece 2 supplies the embedded server through the same
target-provider hook, so this module never starts a server itself.

Fail closed: when xauth yields no cookie, no usable target is returned.
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass, replace
from typing import Callable, Mapping, Optional

X11_AUTH_PROTOCOL = "MIT-MAGIC-COOKIE-1"

_X11_UNIX_DIR = "/tmp/.X11-unix"
_DISPLAY_NUMBER = r"(?P<display>\d{1,5})(?:\.(?P<screen>\d{1,5}))?"
_DISPLAY_ONLY_RE = re.compile(rf"^{_DISPLAY_NUMBER}$")
_XAUTH_TIMEOUT_SECONDS = 5.0
_LOOPBACK_HOST = "127.0.0.1"


@dataclass(frozen=True)
class X11Target:
    """Where a local X server listens, plus the cookie that unlocks it."""

    kind: str  # "tcp" or "unix"
    host: str = ""
    port: int = 0
    path: str = ""
    cookie: bytes | None = None
    display_name: str = ""
    xauth_exe: str = ""
    xauthority: str = ""


def _is_windows(platform: str | None) -> bool:
    name = (platform or os.name).lower()
    return name == "nt" or "win" in name


def parse_display(
    display: str, platform: str | None = None
) -> X11Target | None:
    """Parse a ``$DISPLAY`` value into a connection target.

    Handles ``:0``, ``:0.0``, ``unix:0``, ``localhost:10.0``,
    ``127.0.0.1:0`` and XQuartz launchd paths such as
    ``/private/tmp/.../org.xquartz:0``. Returns None for garbage.

    ``platform`` is ``os.name`` style (``"nt"`` for Windows); when None the
    current platform is used. On Windows a bare ``:N`` / ``unix:N`` means
    TCP 127.0.0.1:6000+N because there is no ``/tmp/.X11-unix`` socket.
    """
    if not isinstance(display, str):
        return None
    text = display.strip()
    if not text or any(char.isspace() or ord(char) < 32 for char in text):
        return None
    # Windows drive paths (``C:\\path:0``, ``C:/path:0``) are never displays.
    if "\\" in text:
        return None
    if re.match(r"^[A-Za-z]:([/\\]|$)", text):
        return None
    windows = _is_windows(platform)
    if "/" in text:
        # XQuartz launchd socket: "<socket-path>:<display>[.<screen>]".
        head, sep, tail = text.rpartition(":")
        if not sep or not head or _DISPLAY_ONLY_RE.fullmatch(tail) is None:
            return None
        match = _DISPLAY_ONLY_RE.fullmatch(tail)
        assert match is not None
        return X11Target(
            kind="unix",
            path=head,
            display_name=text,
        )
    if ":" not in text:
        return None
    head, _, tail = text.rpartition(":")
    match = _DISPLAY_ONLY_RE.fullmatch(tail)
    if match is None:
        return None
    try:
        display_number = int(match.group("display"))
    except ValueError:
        return None
    port = 6000 + display_number
    if port > 65535:
        return None
    if head == "" or head == "unix":
        if windows:
            return X11Target(
                kind="tcp",
                host=_LOOPBACK_HOST,
                port=port,
                display_name=text,
            )
        return X11Target(
            kind="unix",
            path=f"{_X11_UNIX_DIR}/X{display_number}",
            display_name=text,
        )
    if any(ord(char) < 32 for char in head):
        return None
    # IPv6 "[::1]:0" -> host without brackets.
    if head.startswith("[") and head.endswith("]"):
        host = head[1:-1]
        if not host:
            return None
        return X11Target(
            kind="tcp",
            host=host,
            port=port,
            display_name=text,
        )
    if ":" in head:
        return None
    if not head:
        return None
    return X11Target(
        kind="tcp",
        host=head,
        port=port,
        display_name=text,
    )


def xauth_cookie(
    display: str,
    run: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> bytes | None:
    """Return the MIT-MAGIC-COOKIE-1 for ``display`` or None on any failure."""
    if not display or not display.strip():
        return None
    try:
        proc = run(
            ["xauth", "list", display.strip()],
            capture_output=True,
            text=True,
            timeout=_XAUTH_TIMEOUT_SECONDS,
        )
    except Exception:
        return None
    if proc is None or getattr(proc, "returncode", 1) != 0:
        return None
    try:
        output = getattr(proc, "stdout", "") or ""
        for line in output.splitlines():
            fields = line.split()
            if len(fields) >= 3 and fields[-2] == X11_AUTH_PROTOCOL:
                cookie = bytes.fromhex(fields[-1])
                return cookie or None
    except (ValueError, TypeError, IndexError):
        return None
    return None


def posix_target_from_environ(
    environ: Mapping[str, str] = os.environ,
    run: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> X11Target | None:
    """Build the Linux/macOS target from ``DISPLAY`` plus xauth.

    Fail closed: a missing cookie yields None (status ``no_local_cookie``);
    the bridge never forwards with empty auth.
    """
    try:
        display = (environ.get("DISPLAY", "") or "").strip()
    except Exception:
        return None
    if not display:
        return None
    try:
        xauthority_value = (environ.get("XAUTHORITY", "") or "").strip()
    except Exception:
        xauthority_value = ""
    target = parse_display(display, platform="posix")
    if target is None:
        return None
    cookie = xauth_cookie(display, run=run)
    if not cookie:
        return None
    return replace(
        target, cookie=cookie, xauthority=xauthority_value, xauth_exe="xauth"
    )


def default_target_provider() -> Optional[Callable[[], X11Target | None]]:
    """Provider for the current platform, or None where piece 2 owns it."""
    if os.name == "nt":
        return None
    return posix_target_from_environ
