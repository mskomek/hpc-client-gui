"""Embedded VcXsrv process owner (Windows); lazily starts one server."""

from __future__ import annotations

import atexit
import logging
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Optional

from hpc_gui.core.paths import app_data_dir, app_log_dir
from hpc_gui.services import process_registry
from hpc_gui.services.embedded_xserver_status import EmbeddedXStatus
from hpc_gui.services.embedded_xserver_control import (
    STOP_WAIT_SECONDS,
    EmbeddedXServerControlMixin,
)
from hpc_gui.services.embedded_xserver_io import (
    log_indicates_auth_failure,
    per_display_log_path,
    reset_display_log,
    sweep_old_display_logs,
    verify_auth_file_readback,
)
from hpc_gui.services.embedded_xserver_authcheck import (
    enforce_auth_selfcheck,
    probe_unauthenticated_setup,
)
from hpc_gui.services.embedded_xserver_launch import (
    BASE_PORT,
    LOOPBACK_HOST,
    MAX_START_ATTEMPTS,
    REGISTRY_KIND,
    BindProbe,
    ListenProbe,
    FAILURE_COOLDOWN_SECONDS,  # noqa: F401  (re-exported for tests)
    _new_auth_suffix,  # noqa: F401  (re-exported; tests patch it here)
    _new_cookie,
    _pick_display_with_reason,
    _remove_quietly,
    base_vcxsrv_args,
    build_xauthority_bytes,
    default_pid_alive,
    find_vcxsrv_with_source,
    get_x11_share_clipboard,
    kill_and_reap,
    spawn_vcxsrv_process,
    wait_for_port,
    write_xauthority_file,
)
from hpc_gui.ssh.x11_target import X11Target

_log = logging.getLogger(__name__)

# Re-exported for tests and the setup dialog: ``app_data_dir`` and
# ``EmbeddedXStatus`` are patched/used via this module.
_REEXPORTED = (app_data_dir, EmbeddedXStatus)

READY_POLL_INTERVAL_SECONDS = 0.2

Clock = Callable[[], float]
Sleeper = Callable[[float], None]
PidAlive = Callable[[int], bool]


def _is_windows() -> bool:
    try:
        if sys.platform.startswith("win"):
            return True
    except Exception:
        pass
    try:
        return os.name == "nt"
    except Exception:
        return False


class EmbeddedXServer(EmbeddedXServerControlMixin):
    """Process-wide owner of one embedded VcXsrv process (Windows only).

    Clipboard mode comes from the ``x11_share_clipboard`` app setting and is
    applied at start. When the setting changes while the server runs, the
    next ``ensure_started`` restarts it if no forwarder is using it;
    otherwise the running mode is kept and the new mode applies on the next
    start. ``has_active_forwarders`` reports active use (injectable).
    """

    def __init__(
        self, *, bind_probe: BindProbe | None = None,
        listen_probe: ListenProbe | None = None,
        ready_probe: ListenProbe | None = None,
        auth_probe: Callable[[int], int | None] = probe_unauthenticated_setup,
        clock: Clock | None = None, sleep: Sleeper | None = None,
        pid_alive: PidAlive | None = None,
        share_clipboard_reader: Callable[[], bool] | None = None,
        has_active_forwarders: Callable[[], bool] | None = None,
    ) -> None:
        self._state = threading.Lock()
        self._start_cond = threading.Condition(threading.Lock())
        self._start_in_progress = False
        self._bind_probe = bind_probe
        self._listen_probe = listen_probe
        self._ready_probe = ready_probe
        self._auth_probe = auth_probe
        self._clock: Clock = clock or time.monotonic
        self._sleep: Sleeper = sleep or time.sleep
        self._pid_alive: PidAlive = pid_alive or default_pid_alive
        self._proc: subprocess.Popen | None = None
        self._exe: Path | None = None
        self._source: str | None = None
        self._cookie: bytes | None = None
        self._display: int | None = None
        self._auth_path: Path | None = None
        self._target: X11Target | None = None
        self._last_error = ""
        self._last_failure_ts: float | None = None
        self._stop_requested = False
        self._swept = False
        self._share_reader = share_clipboard_reader
        self._has_forwarders = has_active_forwarders
        self._share_clipboard: bool | None = None

    def _desired_share_clipboard(self) -> bool:
        if self._share_reader is not None:
            try:
                return bool(self._share_reader())
            except Exception:
                pass
        try:
            return bool(get_x11_share_clipboard())
        except Exception:
            return False

    def _forwarders_active(self) -> bool:
        if self._has_forwarders is None:
            return False
        try:
            return bool(self._has_forwarders())
        except Exception:
            return True

    def find_exe(self) -> tuple[Path | None, str | None]:
        """Locate VcXsrv; override in tests instead of touching the disk."""
        return find_vcxsrv_with_source()

    def _control_app_data_dir(self) -> Path:
        """Provide the control mixin's data path through this module's facade."""
        try:
            return app_data_dir()
        except Exception:
            from hpc_gui.core.paths import app_data_dir as fallback_app_data_dir

            return fallback_app_data_dir()

    def _control_auth_suffix(self) -> str:
        """Provide a fresh auth suffix through this module's facade."""
        suffix_factory = _new_auth_suffix
        if not callable(suffix_factory):
            from hpc_gui.services.embedded_xserver_launch import (
                _new_auth_suffix as suffix_factory,
            )

        return suffix_factory()

    def _now(self) -> float:
        try:
            return float(self._clock())
        except Exception:
            return time.monotonic()

    def ensure_started(self, timeout: float = 8.0) -> X11Target | None:
        """Start the server if needed and return its target, else None."""
        target = self._take_running()
        if target is not None:
            try:
                desired = self._desired_share_clipboard()
            except Exception:
                return target
            if (
                self._share_clipboard is not None
                and desired == self._share_clipboard
            ):
                return target
            # Unknown stored mode (None) or a changed setting: restart the
            # server when idle so the running mode always matches the mode
            # the server actually started with. While forwarders are active
            # the running mode is kept and applies on the next start.
            if self._forwarders_active():
                return target
            try:
                self.stop()
            except Exception:
                pass
            with self._state:
                self._share_clipboard = None
        if self._cooling_down():
            return None
        with self._start_cond:
            if self._start_in_progress:
                starter = False
            else:
                self._start_in_progress = True
                starter = True
        if not starter:
            with self._start_cond:
                while self._start_in_progress:
                    try:
                        self._start_cond.wait()
                    except Exception:
                        break
            return self._take_running()
        try:
            return self._do_start(timeout=timeout)
        finally:
            with self._start_cond:
                self._start_in_progress = False
                try:
                    self._start_cond.notify_all()
                except Exception:
                    pass

    def _do_start(self, timeout: float) -> X11Target | None:
        self._maybe_sweep_stale()
        try:
            sweep_old_display_logs(app_log_dir())
        except Exception:
            pass
        if self._stop_flagged():
            self._consume_stop_flag()
            return None
        exe, source = self.find_exe()
        if exe is None:
            self._note_failure("VcXsrv executable not found")
            return None
        tried: set[int] = set()
        last_auth_reason: str | None = None
        for _attempt in range(MAX_START_ATTEMPTS):
            if self._stop_flagged():
                self._consume_stop_flag()
                return None
            display, reason = _pick_display_with_reason(
                self._bind_probe, self._listen_probe, exclude=tried
            )
            if display is None:
                self._note_failure(reason)
                return None
            cookie = _new_cookie()
            try:
                raw_auth = self._auth_path_for_run()
                auth_path = raw_auth.resolve()
            except Exception:
                try:
                    auth_path = self._auth_path_for_run().absolute()
                except Exception:
                    self._note_failure("cannot build Xauthority path")
                    return None
            try:
                hostname = socket.gethostname()
            except Exception:
                hostname = ""
            auth_bytes = build_xauthority_bytes(cookie, display, hostname)
            try:
                write_xauthority_file(auth_path, auth_bytes)
            except Exception as exc:
                self._note_failure(
                    f"cannot write Xauthority file ({exc.__class__.__name__})"
                )
                return None
            if not verify_auth_file_readback(
                auth_path, auth_bytes, clock=self._now, sleep=self._sleep
            ):
                _remove_quietly(auth_path)
                reason = f"VcXsrv on :{display} Xauthority readback failed"
                tried.add(display)
                if len(tried) >= MAX_START_ATTEMPTS:
                    self._note_failure(reason)
                    return None
                continue
            if self._stop_flagged():
                _remove_quietly(auth_path)
                self._consume_stop_flag()
                return None
            try:
                share_clipboard = self._desired_share_clipboard()
            except Exception:
                share_clipboard = False
            base_args = base_vcxsrv_args(
                exe, display, share_clipboard=share_clipboard
            )
            # Per-attempt log shares the auth file's random suffix, so a log
            # from a previous attempt can never be read for this attempt.
            try:
                log_dir = app_log_dir()
                suffix = Path(auth_path).name.rsplit(".", 1)[-1].strip()
                if not suffix or "/" in suffix or "\\" in suffix:
                    raise ValueError("bad auth suffix")
                display_log = per_display_log_path(log_dir, display, suffix)
            except Exception:
                _remove_quietly(auth_path)
                reason = f"VcXsrv on :{display} cannot build log path"
                tried.add(display)
                if len(tried) >= MAX_START_ATTEMPTS:
                    self._note_failure(reason)
                    return None
                continue
            try:
                reset_display_log(display_log)
            except Exception:
                pass
            args = base_args + [
                "-logfile", str(display_log),
                "-logverbose", "1",
                "-auth", str(auth_path),
            ]
            try:
                proc = spawn_vcxsrv_process(exe, args, log_path=display_log)
            except Exception as exc:
                _remove_quietly(auth_path)
                name = exc.__class__.__name__
                if isinstance(exc, OSError):
                    self._note_failure(f"cannot open log file ({name})")
                else:
                    self._note_failure(f"cannot start VcXsrv ({name})")
                return None
            port = BASE_PORT + display
            deadline = self._now() + max(0.0, float(timeout))
            ready, exited, stopped = wait_for_port(
                proc,
                port,
                self._is_ready,
                self._now,
                self._sleep,
                deadline,
                self._stop_flagged,
                READY_POLL_INTERVAL_SECONDS,
            )
            if stopped:
                kill_and_reap(proc, STOP_WAIT_SECONDS)
                _remove_quietly(auth_path)
                self._consume_stop_flag()
                return None
            if exited:
                reason = f"VcXsrv on :{display} exited during startup"
            else:
                reason = f"VcXsrv on :{display} did not answer in time"
            if self._stop_flagged():
                kill_and_reap(proc, STOP_WAIT_SECONDS)
                _remove_quietly(auth_path)
                self._consume_stop_flag()
                return None
            if ready:
                auth_reason = enforce_auth_selfcheck(
                    port, self._auth_probe, proc, auth_path, STOP_WAIT_SECONDS)
                if auth_reason is not None:
                    if self._stop_flagged():
                        self._consume_stop_flag()
                        return None
                    _log.warning(
                        "embedded VcXsrv auth self-check failed on :%s; retrying",
                        display,
                    )
                    last_auth_reason = auth_reason
                    tried.add(display)
                    continue
                try:
                    log_failed = log_indicates_auth_failure(display_log)
                except Exception:
                    log_failed = False
                if log_failed:
                    try:
                        kill_and_reap(proc, STOP_WAIT_SECONDS)
                    except Exception:
                        pass
                    try:
                        process_registry.unregister(int(proc.pid))
                    except Exception:
                        pass
                    _remove_quietly(auth_path)
                    _log.warning(
                        "embedded VcXsrv auth log check failed on :%s; retrying",
                        display,
                    )
                    last_auth_reason = (
                        "The X server could not open its authorization file; "
                        "it was stopped for safety."
                    )
                    tried.add(display)
                    continue
                try:
                    process_registry.register(
                        proc.pid,
                        kind=REGISTRY_KIND,
                        cmd=" ".join(base_args),
                        meta={"display": display},
                    )
                except Exception:
                    pass
                with self._state:
                    self._proc = proc
                    self._exe = exe
                    self._source = source
                    self._cookie = cookie
                    self._display = display
                    self._auth_path = auth_path
                    self._share_clipboard = share_clipboard
                    try:
                        xauth_exe = str(Path(exe).parent / "xauth.exe")
                    except Exception:
                        xauth_exe = "xauth.exe"
                    try:
                        xauthority = str(auth_path)
                    except Exception:
                        xauthority = ""
                    self._target = X11Target(
                        kind="tcp",
                        host=LOOPBACK_HOST,
                        port=port,
                        cookie=cookie,
                        display_name=f"{LOOPBACK_HOST}:{display}",
                        xauth_exe=xauth_exe,
                        xauthority=xauthority,
                    )
                    self._last_error = ""
                    self._last_failure_ts = None
                    target = self._target
                _log.info(
                    "embedded VcXsrv started on %s (pid=%s, source=%s)",
                    target.display_name,
                    proc.pid,
                    source,
                )
                return target
            kill_and_reap(proc, STOP_WAIT_SECONDS)
            _remove_quietly(auth_path)
            if exited:
                tried.add(display)
                if len(tried) >= MAX_START_ATTEMPTS:
                    self._note_failure(reason)
                    return None
                continue
            self._note_failure(reason)
            return None
        if last_auth_reason is not None:
            self._note_failure(last_auth_reason)
        return None


_instance: EmbeddedXServer | None = None
_instance_lock = threading.Lock()
_atexit_registered = False


def get_embedded_xserver() -> EmbeddedXServer:
    """Process-wide singleton owning the embedded VcXsrv process."""
    global _instance, _atexit_registered
    if _instance is None:
        with _instance_lock:
            if _instance is None:
                from hpc_gui.ssh.x11_forwarding import active_forwarder_count

                _instance = EmbeddedXServer(
                    has_active_forwarders=lambda: active_forwarder_count() > 0
                )
                if not _atexit_registered:
                    try:
                        atexit.register(_instance.stop)
                    except Exception:
                        pass
                    _atexit_registered = True
    assert _instance is not None
    return _instance


def windows_target_provider(timeout: float = 8.0) -> Optional[X11Target]:
    """Windows X11 target (else None); connect-worker thread only, may block."""
    if not _is_windows():
        return None
    try:
        return get_embedded_xserver().ensure_started(timeout=timeout)
    except Exception as exc:
        _log.debug("embedded VcXsrv provider failed: %s", exc.__class__.__name__)
        return None
