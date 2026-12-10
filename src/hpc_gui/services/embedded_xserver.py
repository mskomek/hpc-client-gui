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
from hpc_gui.services.embedded_xserver_authcheck import (
    enforce_auth_selfcheck,
    probe_unauthenticated_setup,
)
from hpc_gui.services.embedded_xserver_launch import (
    AUTH_DIRNAME,
    BASE_PORT,
    FAILURE_COOLDOWN_SECONDS,
    LOG_FILENAME,
    LOOPBACK_HOST,
    MAX_START_ATTEMPTS,
    REGISTRY_KIND,
    BindProbe,
    ListenProbe,
    _new_auth_suffix,
    _new_cookie,
    _pick_display_with_reason,
    _remove_quietly,
    base_vcxsrv_args,
    build_xauthority_bytes,
    default_pid_alive,
    find_vcxsrv_with_source,
    kill_and_reap,
    spawn_vcxsrv_process,
    sweep_stale_auth_files,
    terminate_and_reap,
    wait_for_port,
    write_xauthority_file,
)
from hpc_gui.ssh.x11_target import X11Target

_log = logging.getLogger(__name__)

STOP_WAIT_SECONDS = 2.0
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


class EmbeddedXServer:
    """Process-wide owner of one embedded VcXsrv process (Windows only)."""

    def __init__(
        self, *, bind_probe: BindProbe | None = None,
        listen_probe: ListenProbe | None = None,
        ready_probe: ListenProbe | None = None,
        auth_probe: Callable[[int], int | None] = probe_unauthenticated_setup,
        clock: Clock | None = None, sleep: Sleeper | None = None,
        pid_alive: PidAlive | None = None,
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

    def find_exe(self) -> tuple[Path | None, str | None]:
        """Locate VcXsrv; override in tests instead of touching the disk."""
        return find_vcxsrv_with_source()

    def _now(self) -> float:
        try:
            return float(self._clock())
        except Exception:
            return time.monotonic()

    def _auth_path_for_run(self) -> Path:
        suffix = _new_auth_suffix()
        return app_data_dir() / AUTH_DIRNAME / f"Xauthority.{os.getpid()}.{suffix}"

    def _is_ready(self, port: int) -> bool:
        probe = self._ready_probe
        if probe is None:
            from hpc_gui.services.embedded_xserver_launch import (
                is_loopback_listening as _probe,
            )

            probe = _probe
        try:
            return bool(probe(port))
        except Exception:
            return False

    def _stop_flagged(self) -> bool:
        with self._state:
            return self._stop_requested

    def _consume_stop_flag(self) -> bool:
        with self._state:
            flagged = self._stop_requested
            if flagged:
                self._stop_requested = False
            return flagged

    def _note_failure_locked(self, reason: str) -> None:
        self._last_error = reason
        self._last_failure_ts = self._now()
        _log.warning("embedded VcXsrv not started: %s", reason)

    def _note_failure(self, reason: str) -> None:
        with self._state:
            self._note_failure_locked(reason)

    def _cooling_down(self) -> bool:
        with self._state:
            if self._last_failure_ts is None:
                return False
            return self._now() - self._last_failure_ts < FAILURE_COOLDOWN_SECONDS

    def _maybe_sweep_stale(self) -> None:
        with self._state:
            if self._swept:
                return
            self._swept = True
        try:
            x11_dir = app_data_dir() / AUTH_DIRNAME
        except Exception:
            return
        try:
            sweep_stale_auth_files(x11_dir, os.getpid(), self._pid_alive)
        except Exception:
            pass

    def _take_running(self) -> X11Target | None:
        """Return live target; reap a dead server (unregister + file)."""
        with self._state:
            proc = self._proc
            target = self._target
            if proc is None or target is None:
                return None
            try:
                alive = proc.poll() is None
            except Exception:
                alive = False
            if alive:
                return target
            old_pid: int | None = None
            try:
                old_pid = int(proc.pid)
            except Exception:
                old_pid = None
            old_auth = self._auth_path
            self._proc = None
            self._target = None
            self._cookie = None
            self._display = None
            self._auth_path = None
        if old_pid is not None:
            try:
                process_registry.unregister(old_pid)
            except Exception:
                pass
        _remove_quietly(old_auth)
        return None

    def ensure_started(self, timeout: float = 8.0) -> X11Target | None:
        """Start the server if needed and return its target, else None."""
        target = self._take_running()
        if target is not None:
            return target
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
            try:
                write_xauthority_file(
                    auth_path,
                    build_xauthority_bytes(cookie, display, hostname),
                )
            except Exception as exc:
                self._note_failure(
                    f"cannot write Xauthority file ({exc.__class__.__name__})"
                )
                return None
            if self._stop_flagged():
                _remove_quietly(auth_path)
                self._consume_stop_flag()
                return None
            base_args = base_vcxsrv_args(exe, display)
            args = base_args + ["-auth", str(auth_path)]
            try:
                proc = spawn_vcxsrv_process(exe, args, log_path=app_log_dir() / LOG_FILENAME)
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
                    self._target = X11Target(
                        kind="tcp",
                        host=LOOPBACK_HOST,
                        port=port,
                        cookie=cookie,
                        display_name=f"{LOOPBACK_HOST}:{display}",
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

    def status(self) -> EmbeddedXStatus:
        """Current snapshot for the UI; never starts or stops anything."""
        with self._state:
            proc = self._proc
            target = self._target
            try:
                running = (
                    proc is not None
                    and target is not None
                    and proc.poll() is None
                )
            except Exception:
                running = False
            if running and target is not None:
                return EmbeddedXStatus(
                    available=True,
                    source=self._source,
                    running=True,
                    display=target.display_name,
                    last_error=self._last_error,
                )
            dead_pid: int | None = None
            dead_auth: Path | None = None
            if proc is not None:
                try:
                    dead_pid = int(proc.pid)
                except Exception:
                    dead_pid = None
                dead_auth = self._auth_path
                self._proc = None
                self._target = None
                self._cookie = None
                self._display = None
                self._auth_path = None
            last_error = self._last_error
        if dead_pid is not None:
            try:
                process_registry.unregister(dead_pid)
            except Exception:
                pass
            _remove_quietly(dead_auth)
        exe, source = self.find_exe()
        return EmbeddedXStatus(
            available=exe is not None,
            source=source,
            running=False,
            display=None,
            last_error=last_error,
        )

    def stop(self) -> None:
        """Stop only the process this object started; safe to call twice."""
        with self._state:
            self._stop_requested = True
            proc, self._proc = self._proc, None
            auth_path, self._auth_path = self._auth_path, None
            self._target = None
            self._cookie = None
            self._display = None
            in_progress = self._start_in_progress
        if proc is None:
            if not in_progress:
                with self._state:
                    if not self._start_in_progress:
                        self._stop_requested = False
            if auth_path is not None:
                _remove_quietly(auth_path)
            return
        exited = terminate_and_reap(proc, STOP_WAIT_SECONDS)
        if not exited:
            _log.warning(
                "embedded VcXsrv pid=%s did not exit after kill",
                getattr(proc, "pid", "?"),
            )
        try:
            process_registry.unregister(proc.pid)
        except Exception:
            pass
        _remove_quietly(auth_path)
        with self._state:
            if not self._start_in_progress:
                self._stop_requested = False


_instance: EmbeddedXServer | None = None
_instance_lock = threading.Lock()
_atexit_registered = False


def get_embedded_xserver() -> EmbeddedXServer:
    """Process-wide singleton owning the embedded VcXsrv process."""
    global _instance, _atexit_registered
    if _instance is None:
        with _instance_lock:
            if _instance is None:
                _instance = EmbeddedXServer()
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
