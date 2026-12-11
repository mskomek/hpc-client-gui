"""X11 shell opening: plain or X11 shell plus status bookkeeping.

Keeps ``client.py`` small; the bridge itself lives in ``x11_forwarding``.
No wx imports.
"""

from __future__ import annotations

import os
from typing import Callable

from hpc_gui.ssh.x11_forwarding import X11Forwarder, X11Status
from hpc_gui.ssh.x11_target import (
    X11_AUTH_PROTOCOL,
    X11Target,
    default_target_provider,
    parse_display,
)
from hpc_gui.ssh.x11_untrusted import derive_untrusted_cookie


def open_shell_with_x11(
    transport,
    forwarder: X11Forwarder,
    *,
    term: str = "xterm",
    width: int = 80,
    height: int = 24,
    log: Callable[[str], None] | None = None,
) -> tuple[object, X11Status]:
    """Open ``open_session -> get_pty -> request_x11 -> invoke_shell``.

    A refused ``x11-req`` closes the first channel, so the shell is retried
    on a fresh channel and the status reports ``refused`` with the reason
    instead of failing the connection. ``get_pty``/``invoke_shell`` failures
    close the current channel and propagate to the caller.
    """
    note = log or (lambda _message: None)
    channel = transport.open_session()
    try:
        channel.get_pty(term, width, height)
    except Exception:
        try:
            channel.close()
        except Exception:
            pass
        raise
    try:
        channel.request_x11(
            auth_protocol=X11_AUTH_PROTOCOL,
            auth_cookie=forwarder.fake_cookie_hex,
            handler=forwarder.handle,
        )
    except Exception as exc:
        reason = f"x11 request refused ({exc.__class__.__name__})"
        try:
            note("SSH: server refused X11; shell continues without X11")
        except Exception:
            pass
        try:
            channel.close()
        except Exception:
            pass
        channel = transport.open_session()
        try:
            channel.get_pty(term, width, height)
            channel.invoke_shell()
        except Exception:
            try:
                channel.close()
            except Exception:
                pass
            raise
        return channel, X11Status("refused", reason)
    if getattr(channel, "closed", False):
        try:
            note("SSH: server refused X11; shell continues without X11")
        except Exception:
            pass
        try:
            channel.close()
        except Exception:
            pass
        channel = transport.open_session()
        try:
            channel.get_pty(term, width, height)
            channel.invoke_shell()
        except Exception:
            try:
                channel.close()
            except Exception:
                pass
            raise
        return channel, X11Status("refused", "x11 request refused")
    try:
        channel.invoke_shell()
    except Exception:
        try:
            channel.close()
        except Exception:
            pass
        raise
    return channel, X11Status("ok", "")


def _classify_no_target() -> X11Status:
    """Distinguish ``no_local_server`` (no display) from ``no_local_cookie``."""
    try:
        display = (os.environ.get("DISPLAY", "") or "").strip()
    except Exception:
        return X11Status("no_local_cookie", "no local X cookie")
    if not display:
        return X11Status("no_local_server", "no local X server target")
    try:
        if parse_display(display) is None:
            return X11Status("no_local_server", "no local X server target")
    except Exception:
        return X11Status("no_local_server", "no local X server target")
    return X11Status("no_local_cookie", "no local X cookie")


class X11ShellOpener:
    """Per-connection X11 shell state owned by ``SSHClientWrapper``.

    Keeps ``client.py`` small: provider selection, status bookkeeping and
    forwarder teardown live here, while the wrapper only delegates its
    ``_invoke_shell`` and shutdown hooks.
    """

    def __init__(self, log: Callable[[str], None] | None = None) -> None:
        self._log = log or (lambda _message: None)
        self._provider = default_target_provider()
        self._forwarder: X11Forwarder | None = None
        self.status = X11Status("off", "")
        # Monotonic shell-start counter. ``announce_x11_status`` remembers the
        # last value it announced on the owning ssh object, so a second attach
        # of the same shell emits no duplicate line while a fresh shell (new
        # sequence value) announces again.
        self._shell_seq = 0

    def set_target_provider(
        self, provider: Callable[[], X11Target | None] | None
    ) -> None:
        """Piece 2 plugs the embedded Windows server in through this hook."""
        self._provider = provider

    @staticmethod
    def _as_int(value: object, fallback: int) -> int:
        try:
            return max(1, int(value))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return fallback

    def _untrusted_cookie_for(
        self, target_now: X11Target
    ) -> tuple[bytes | None, str]:
        """Derive the restricted cookie for ``target_now`` or (None, reason)."""
        try:
            display = str(getattr(target_now, "display_name", "") or "").strip()
        except Exception:
            display = ""
        if not display:
            try:
                display = (os.environ.get("DISPLAY", "") or "").strip()
            except Exception:
                display = ""
        if not display:
            return None, "no display for untrusted X11 setup"
        try:
            xauth_exe = str(getattr(target_now, "xauth_exe", "") or "").strip()
        except Exception:
            xauth_exe = ""
        try:
            xauthority = str(getattr(target_now, "xauthority", "") or "").strip()
        except Exception:
            xauthority = ""
        cookie = derive_untrusted_cookie(
            display,
            xauth_exe=xauth_exe or "xauth",
            xauthority=xauthority or None,
        )
        if not cookie:
            return None, "restricted X11 setup failed"
        return cookie, ""

    def invoke_shell(self, wrapper, **kwargs):
        """Open a plain or X11 shell and remember the X11 status."""
        from dataclasses import replace

        self._shell_seq += 1
        info = getattr(wrapper, "info", None)
        want_x11 = bool(getattr(info, "x11_forwarding", False))
        trusted = bool(getattr(info, "x11_trusted", False))
        provider = self._provider
        if not want_x11:
            self.status = X11Status("off", "")
            self.close()
            return wrapper.client.invoke_shell(**kwargs)
        if provider is None:
            self.status = X11Status("no_local_server", "no local X server target")
            self.close()
            return wrapper.client.invoke_shell(**kwargs)
        try:
            target_now = provider()
        except Exception:
            target_now = None
        if target_now is None or not getattr(target_now, "cookie", None):
            self.status = _classify_no_target()
            self.close()
            return wrapper.client.invoke_shell(**kwargs)
        forward_target = target_now
        forward_provider = provider
        if not trusted:
            derived, reason = self._untrusted_cookie_for(target_now)
            if not derived:
                self.status = X11Status("untrusted_failed", reason)
                self.close()
                return wrapper.client.invoke_shell(**kwargs)
            try:
                forward_target = replace(target_now, cookie=derived)
            except Exception:
                # Never mutate a provider target: fail closed instead.
                self.status = X11Status("untrusted_failed", reason)
                self.close()
                return wrapper.client.invoke_shell(**kwargs)
            try:
                target_check = provider()
            except Exception:
                target_check = None
            if (
                target_check is None
                or getattr(target_check, "host", None)
                != getattr(target_now, "host", None)
                or getattr(target_check, "port", None)
                != getattr(target_now, "port", None)
                or str(getattr(target_check, "display_name", "") or "")
                != str(getattr(target_now, "display_name", "") or "")
                or str(getattr(target_check, "xauthority", "") or "")
                != str(getattr(target_now, "xauthority", "") or "")
            ):
                self.status = X11Status(
                    "untrusted_failed",
                    "local X server restarted during restricted X11 setup",
                )
                self.close()
                return wrapper.client.invoke_shell(**kwargs)
            derived_host = getattr(target_now, "host", None)
            derived_port = getattr(target_now, "port", None)
            derived_xauthority = str(
                getattr(target_now, "xauthority", "") or ""
            )

            def _untrusted_provider(
                _derived=forward_target,
                _host=derived_host,
                _port=derived_port,
                _xauthority=derived_xauthority,
            ):
                """Per-channel provider: derived cookie only while fresh.

                Calls the real provider each time and returns the derived
                target only while host, port and xauthority still match the
                target it was derived for; otherwise None so the channel is
                refused. It never returns the trusted target.
                """
                try:
                    current = provider()
                except Exception:
                    return None
                if current is None:
                    return None
                try:
                    if (
                        getattr(current, "host", None) != _host
                        or getattr(current, "port", None) != _port
                        or str(getattr(current, "xauthority", "") or "")
                        != _xauthority
                    ):
                        return None
                except Exception:
                    return None
                return _derived

            forward_provider = _untrusted_provider
        transport = wrapper.client.get_transport()
        forwarder = X11Forwarder(forward_provider, log=wrapper.log)
        self.close()
        self._forwarder = forwarder
        try:
            channel, status = open_shell_with_x11(
                transport,
                forwarder,
                term=str(kwargs.get("term", "xterm") or "xterm"),
                width=self._as_int(kwargs.get("width", 80), 80),
                height=self._as_int(kwargs.get("height", 24), 24),
                log=wrapper.log,
            )
        except Exception:
            try:
                forwarder.close()
            except Exception:
                pass
            if self._forwarder is forwarder:
                self._forwarder = None
            self.status = X11Status("off", "")
            raise
        if status.state == "ok":
            self.status = X11Status(
                "ok_trusted" if trusted else "ok_restricted", status.reason
            )
        else:
            self.status = status
        if status.state == "refused":
            try:
                forwarder.close()
            except Exception:
                pass
            if self._forwarder is forwarder:
                self._forwarder = None
        return channel

    def shutdown(self) -> None:
        """Shell stopped: close forwarding and drop the status.

        A reused wrapper must never report a stale status; the next shell
        start (new ``_shell_seq``) sets a fresh one.
        """
        self.close()
        self.status = X11Status("off", "")

    def close(self) -> None:
        forwarder, self._forwarder = self._forwarder, None
        if forwarder is not None:
            try:
                forwarder.close()
            except Exception:
                pass
