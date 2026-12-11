"""Lifecycle mixin for the embedded VcXsrv owner (piece 8).

Hosts ``status()``, ``stop()`` and small start-state helpers so
``embedded_xserver.py`` stays under the file-size limit. No cookie values
are ever logged.
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from typing import TYPE_CHECKING

from hpc_gui.services.embedded_xserver_status import EmbeddedXStatus

if TYPE_CHECKING:
    import subprocess as _subprocess

STOP_WAIT_SECONDS = 2.0

_log = logging.getLogger(__name__)


class EmbeddedXServerControlMixin:
    """Status snapshot + stop + start-state helpers."""

    def _auth_path_for_run(self) -> Path:  # type: ignore[no-redef]
        from hpc_gui.services.embedded_xserver_launch import (
            AUTH_DIRNAME as _dirname,
        )

        try:
            from hpc_gui.services import embedded_xserver as _ex

            data_dir = _ex.app_data_dir()  # type: ignore[attr-defined]
        except Exception:
            from hpc_gui.core.paths import app_data_dir as _data_dir

            data_dir = _data_dir()
        try:
            from hpc_gui.services import embedded_xserver as _ex2

            suffix_fn = getattr(_ex2, "_new_auth_suffix", None)
        except Exception:
            suffix_fn = None
        if not callable(suffix_fn):
            from hpc_gui.services.embedded_xserver_launch import (
                _new_auth_suffix as _suffix,
            )

            suffix_fn = _suffix
        suffix = suffix_fn()
        return data_dir / _dirname / f"Xauthority.{os.getpid()}.{suffix}"

    def _is_ready(self, port: int) -> bool:  # type: ignore[no-redef]
        probe = self._ready_probe  # type: ignore[attr-defined]
        if probe is None:
            from hpc_gui.services.embedded_xserver_launch import (
                is_loopback_listening as _probe,
            )

            probe = _probe
        try:
            return bool(probe(port))
        except Exception:
            return False

    def _stop_flagged(self) -> bool:  # type: ignore[no-redef]
        with self._state:  # type: ignore[attr-defined]
            return self._stop_requested  # type: ignore[attr-defined]

    def _consume_stop_flag(self) -> bool:  # type: ignore[no-redef]
        with self._state:  # type: ignore[attr-defined]
            flagged = self._stop_requested  # type: ignore[attr-defined]
            if flagged:
                self._stop_requested = False  # type: ignore[attr-defined]
            return flagged

    def _note_failure_locked(self, reason: str) -> None:  # type: ignore[no-redef]
        self._last_error = reason  # type: ignore[attr-defined]
        try:
            self._last_failure_ts = self._now()  # type: ignore[attr-defined]
        except Exception:
            try:
                self._last_failure_ts = time.monotonic()  # type: ignore[attr-defined]
            except Exception:
                pass
        _log.warning("embedded VcXsrv not started: %s", reason)

    def _note_failure(self, reason: str) -> None:  # type: ignore[no-redef]
        with self._state:  # type: ignore[attr-defined]
            self._note_failure_locked(reason)  # type: ignore[attr-defined]

    def _cooling_down(self) -> bool:  # type: ignore[no-redef]
        from hpc_gui.services.embedded_xserver_launch import (
            FAILURE_COOLDOWN_SECONDS as _cooldown,
        )

        with self._state:  # type: ignore[attr-defined]
            if self._last_failure_ts is None:  # type: ignore[attr-defined]
                return False
            try:
                now = self._now()  # type: ignore[attr-defined]
            except Exception:
                now = time.monotonic()
            return now - self._last_failure_ts < _cooldown  # type: ignore[attr-defined]

    def _maybe_sweep_stale(self) -> None:  # type: ignore[no-redef]
        with self._state:  # type: ignore[attr-defined]
            if self._swept:  # type: ignore[attr-defined]
                return
            self._swept = True  # type: ignore[attr-defined]
        try:
            try:
                from hpc_gui.services import embedded_xserver as _ex

                data_dir_fn = getattr(_ex, "app_data_dir", None)
            except Exception:
                data_dir_fn = None
            if not callable(data_dir_fn):
                from hpc_gui.core.paths import app_data_dir as _data_dir

                data_dir_fn = _data_dir
            from hpc_gui.services.embedded_xserver_launch import (
                AUTH_DIRNAME as _dirname,
            )
            from hpc_gui.services.embedded_xserver_launch import (
                sweep_stale_auth_files as _sweep,
            )

            x11_dir = data_dir_fn() / _dirname
        except Exception:
            return
        try:
            _sweep(x11_dir, os.getpid(), self._pid_alive)  # type: ignore[attr-defined]
        except Exception:
            pass

    def _take_running(self):  # type: ignore[no-redef]
        """Return live target; reap a dead server (unregister + file)."""
        from hpc_gui.services import process_registry as _registry
        from hpc_gui.services.embedded_xserver_launch import _remove_quietly

        with self._state:  # type: ignore[attr-defined]
            proc = self._proc  # type: ignore[attr-defined]
            target = self._target  # type: ignore[attr-defined]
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
            old_auth = self._auth_path  # type: ignore[attr-defined]
            self._proc = None  # type: ignore[attr-defined]
            self._target = None  # type: ignore[attr-defined]
            self._cookie = None  # type: ignore[attr-defined]
            self._display = None  # type: ignore[attr-defined]
            self._auth_path = None  # type: ignore[attr-defined]
            self._share_clipboard = None  # type: ignore[attr-defined]
        if old_pid is not None:
            try:
                _registry.unregister(old_pid)
            except Exception:
                pass
        _remove_quietly(old_auth)
        return None


    def status(self) -> EmbeddedXStatus:  # type: ignore[no-redef]
        """Current snapshot for the UI; never starts or stops anything."""
        from hpc_gui.services import process_registry as _registry
        from hpc_gui.services.embedded_xserver_launch import _remove_quietly

        with self._state:  # type: ignore[attr-defined]
            proc = self._proc  # type: ignore[attr-defined]
            target = self._target  # type: ignore[attr-defined]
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
                    source=self._source,  # type: ignore[attr-defined]
                    running=True,
                    display=target.display_name,
                    last_error=self._last_error,  # type: ignore[attr-defined]
                )
            dead_pid: int | None = None
            dead_auth: Path | None = None
            if proc is not None:
                try:
                    dead_pid = int(proc.pid)
                except Exception:
                    dead_pid = None
                dead_auth = self._auth_path  # type: ignore[attr-defined]
                self._proc = None  # type: ignore[attr-defined]
                self._target = None  # type: ignore[attr-defined]
                self._cookie = None  # type: ignore[attr-defined]
                self._display = None  # type: ignore[attr-defined]
                self._auth_path = None  # type: ignore[attr-defined]
                self._share_clipboard = None  # type: ignore[attr-defined]
            last_error = self._last_error  # type: ignore[attr-defined]
        if dead_pid is not None:
            try:
                _registry.unregister(dead_pid)
            except Exception:
                pass
            _remove_quietly(dead_auth)
        exe, source = self.find_exe()  # type: ignore[attr-defined]
        return EmbeddedXStatus(
            available=exe is not None,
            source=source,
            running=False,
            display=None,
            last_error=last_error,
        )

    def stop(self) -> None:  # type: ignore[no-redef]
        """Stop only the process this object started; safe to call twice."""
        from hpc_gui.services import process_registry as _registry
        from hpc_gui.services.embedded_xserver_launch import (
            _remove_quietly,
            terminate_and_reap,
        )

        with self._state:  # type: ignore[attr-defined]
            self._stop_requested = True  # type: ignore[attr-defined]
            proc, self._proc = self._proc, None  # type: ignore[attr-defined]
            auth_path, self._auth_path = (  # type: ignore[attr-defined]
                self._auth_path,  # type: ignore[attr-defined]
                None,
            )
            self._target = None  # type: ignore[attr-defined]
            self._cookie = None  # type: ignore[attr-defined]
            self._display = None  # type: ignore[attr-defined]
            self._share_clipboard = None  # type: ignore[attr-defined]
            in_progress = self._start_in_progress  # type: ignore[attr-defined]
        if proc is None:
            if not in_progress:
                with self._state:  # type: ignore[attr-defined]
                    if not self._start_in_progress:  # type: ignore[attr-defined]
                        self._stop_requested = False  # type: ignore[attr-defined]
            if auth_path is not None:
                _remove_quietly(auth_path)
            return
        exited = terminate_and_reap(proc, STOP_WAIT_SECONDS)
        if not exited:
            import logging as _logging

            _logging.getLogger(__name__).warning(
                "embedded VcXsrv pid=%s did not exit after kill",
                getattr(proc, "pid", "?"),
            )
        try:
            _registry.unregister(proc.pid)
        except Exception:
            pass
        _remove_quietly(auth_path)
        with self._state:  # type: ignore[attr-defined]
            if not self._start_in_progress:  # type: ignore[attr-defined]
                self._stop_requested = False  # type: ignore[attr-defined]


__all__ = ["STOP_WAIT_SECONDS", "EmbeddedXServerControlMixin"]
