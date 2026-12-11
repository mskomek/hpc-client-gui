"""wx shell connections workflows."""
from __future__ import annotations

import logging
from pathlib import Path
from hpc_gui.wx_shell_file_transfer import _cancel_transfer_sessions
from hpc_gui.wx_shell_files import _remote_files_callbacks
from hpc_gui.wx_shell_window_support import _update_shell_status_text
from hpc_gui.wx_shell_quota import clear_shell_quota, start_shell_quota
from hpc_gui.wx_terminal import close_session_terminals

_log = logging.getLogger(__name__)


def _connection_callbacks(session_state, parent, lifecycle):
    from hpc_gui.config.storage import load_profiles

    profiles = load_profiles()

    def unregister_session_cleanup(session=None):
        registration = session_state.get("_ssh_cleanup_registration")
        if not isinstance(registration, tuple) or len(registration) != 2:
            return
        owner, cleanup = registration
        if session is not None and owner is not session:
            return
        if lifecycle is not None:
            lifecycle.unregister_cleanup(cleanup)
        session_state.pop("_ssh_cleanup_registration", None)

    def on_connected(session):
        if getattr(lifecycle, "shutdown_started", False):
            from hpc_gui.services.connection_controller import close_session
            if session is not session_state.get("session"):
                close_session(session)
            return
        previous = session_state.get("session")
        previous_generation = session_state.get("generation", 0)
        unregister_session_cleanup()
        if isinstance(previous, dict) and previous is not session:
            from hpc_gui.services.connection_controller import close_session

            close_session(previous)
        session_state["session"] = session
        session_state["connection_status"] = "connected"
        session_state["generation"] = session_state.get("generation", 0) + 1
        if isinstance(previous, dict):
            close_session_terminals(
                parent,
                previous.get("ssh"),
                session_owner=previous,
                session_generation=previous_generation,
            )
        profile = session.get("profile") if isinstance(session, dict) else None
        remote_directories = {"home_dir": "", "scratch_dir": ""}
        if isinstance(profile, dict):
            try:
                from hpc_gui.config.system_profile import (
                    profile_remote_directories,
                    profile_system_settings,
                )

                profile["system"] = profile_system_settings(profile)
                remote_directories = profile_remote_directories(profile)
            except (AttributeError, TypeError, ValueError):
                pass
        file_manager = profile.get("file_manager") if isinstance(profile, dict) else None
        local_start_dir = file_manager.get("local_start_dir") if isinstance(file_manager, dict) else ""
        local_panel = session_state.get("_embedded_local_files_panel")
        if local_panel is not None and isinstance(local_start_dir, str) and local_start_dir.strip():
            target = Path(local_start_dir).expanduser()
            if target.is_dir():
                try:
                    local_panel._wx_local_navigate(target)
                    local_panel._wx_local_refresh()
                except (OSError, RuntimeError):
                    pass
        ssh = session.get("ssh") if isinstance(session, dict) else None
        if lifecycle is not None and ssh is not None and callable(getattr(ssh, "close", None)):
            cleanup = ssh.close
            lifecycle.register_cleanup(cleanup, worker_safe=True)
            session_state["_ssh_cleanup_registration"] = (session, cleanup)
        # keep embedded terminal in sync with new ssh
        try:
            panel = session_state.get("_embedded_terminal_panel")
            if panel is not None and hasattr(panel, "_wx_terminal_set_ssh"):
                panel._wx_terminal_set_ssh(ssh)
                activate_output = getattr(ssh, "activate_shell_output", None)
                if callable(activate_output):
                    # Flush held remote output first, then announce: the X11
                    # line is delivered through the same shell-session path,
                    # so it always follows MOTD (never precedes it).
                    activate_output()
                try:
                    from hpc_gui.x11_session_support import announce_x11_status_safe as _announce_x11

                    _announce_x11(ssh)
                except Exception as exc:
                    _log.warning(
                        "X11: status announcement failed (%s: %s)",
                        exc.__class__.__name__,
                        exc,
                    )
        except Exception as exc:
            _log.warning("X11: terminal attach failed (%s: %s)", exc.__class__.__name__, exc)
        for panel_key in ("_embedded_jobs_panel", "_embedded_remote_files_panel"):
            try:
                panel = session_state.get(panel_key)
                if panel is not None and hasattr(panel, "_wx_jobs_set_session"):
                    panel._wx_jobs_set_session(session)
                if panel is not None and hasattr(panel, "_wx_remote_set_navigation_store"):
                    panel._wx_remote_set_navigation_store(
                        _remote_files_callbacks(session_state, parent, lifecycle)["navigation_store"]
                    )
                if panel is not None and hasattr(panel, "_wx_remote_set_provider_filters"):
                    cbs = _remote_files_callbacks(session_state, parent, lifecycle)
                    panel._wx_remote_set_provider_filters(cbs.get("provider_filters"), cbs.get("plugin_filters"))
                if panel_key == "_embedded_remote_files_panel" and panel is not None:
                    controls = getattr(panel, "_wx_remote_controls", {})
                    target = remote_directories.get("home_dir") or remote_directories.get("scratch_dir")
                    navigate = controls.get("navigate") if isinstance(controls, dict) else None
                    load = controls.get("load") if isinstance(controls, dict) else None
                    if target and callable(navigate) and callable(load):
                        navigate(target)
                        load()
            except Exception:
                pass
        # W24 DIR-SESSION-001 / SESSION-REBIND-001: rebind directories storage
        # roots from the CURRENT session after connect.
        try:
            dirs_panel = session_state.get("_embedded_directories_panel")
            if dirs_panel is not None and hasattr(dirs_panel, "_wx_dirs_rebind"):
                dirs_panel._wx_dirs_rebind(session_state)
        except Exception:
            pass
        import wx

        start_shell_quota(session_state, session, lifecycle, lambda callback: wx.CallAfter(callback),
                          lambda: _update_shell_status_text(parent, session_state))
        # W55 A1 (HPC-W10-GJ2-030): the shell status bar is the canonical
        # connection indicator; reflect the new session immediately.
        _update_shell_status_text(parent, session_state)
        try:
            from hpc_gui.wx_shell_events import _select_embedded_page

            _select_embedded_page(session_state, parent, "NAV-TERMINAL")
        except Exception:
            pass

    def on_disconnected(session):
        if session is None or session_state.get("session") is not session:
            return
        unregister_session_cleanup(session)
        disconnected_generation = session_state.get("generation", 0)
        # Graceful/transport-loss teardown (CONN-004/TODO-007): drop the dead
        # session from the canonical model and mint a fresh generation so
        # every domain re-resolves to "no session". Jobs/remote/transfers/
        # editor callbacks resolve the session live, so they gate
        # truthfully once it is None; the terminal write path is
        # neutralized explicitly so input cannot reach a dead transport.
        clear_shell_quota(session_state)
        session_state["session"] = None
        session_state["connection_status"] = "disconnected"
        session_state["generation"] = session_state.get("generation", 0) + 1
        if isinstance(session, dict):
            close_session_terminals(
                parent,
                session.get("ssh"),
                session_owner=session,
                session_generation=disconnected_generation,
            )
        try:
            panel = session_state.get("_embedded_terminal_panel")
            if panel is not None and hasattr(panel, "_wx_terminal_set_ssh"):
                panel._wx_terminal_set_ssh(None)
        except Exception:
            pass
        for panel_key in ("_embedded_jobs_panel", "_embedded_remote_files_panel"):
            try:
                panel = session_state.get(panel_key)
                if panel is not None and hasattr(panel, "_wx_jobs_set_session"):
                    panel._wx_jobs_set_session(None)
            except Exception:
                pass
        # W24 SESSION-DISCONNECT-001 / DIR-009: explicit disconnected state,
        # never a stale listing or placeholder root presented as valid.
        try:
            dirs_panel = session_state.get("_embedded_directories_panel")
            if dirs_panel is not None and hasattr(dirs_panel, "_wx_dirs_disconnected"):
                dirs_panel._wx_dirs_disconnected()
        except Exception:
            pass
        # W25 XFER-013: invalidate in-flight remote transfers predictably on
        # disconnect instead of leaving them parked on a dead transport.
        _cancel_transfer_sessions(session_state)
        # W55 A1 (HPC-W10-GJ2-030): drop the stale profile from the shell
        # status bar the moment the session is gone.
        _update_shell_status_text(parent, session_state)

    return {"profiles": profiles, "lifecycle": lifecycle, "on_connected": on_connected, "on_disconnected": on_disconnected}
