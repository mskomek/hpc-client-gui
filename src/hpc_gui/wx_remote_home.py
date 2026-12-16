"""Initialize the embedded remote browser at the connected user's home."""

from __future__ import annotations

from threading import Thread


def initialize_remote_home(session_state, parent, home_dir=""):
    """Navigate and load the remote home, resolving SFTP home off the GUI thread."""
    session = session_state.get("session")
    if not isinstance(session, dict):
        return
    if not home_dir:
        profile = session.get("profile")
        if isinstance(profile, dict):
            try:
                from hpc_gui.config.system_profile import profile_remote_directories

                home_dir = profile_remote_directories(profile).get("home_dir", "")
            except (AttributeError, TypeError, ValueError):
                pass
            if not home_dir:
                system = profile.get("system")
                configured_home = profile.get("home_dir")
                if not configured_home and isinstance(system, dict):
                    configured_home = system.get("home_dir")
                home_dir = configured_home if isinstance(configured_home, str) else ""

    def apply(path):
        if not path or session_state.get("session") is not session:
            return
        panel = session_state.get("_embedded_remote_files_panel")
        controls = getattr(panel, "_wx_remote_controls", {}) if panel is not None else {}
        navigate, load = controls.get("navigate"), controls.get("load")
        if callable(navigate) and callable(load):
            navigate(path)
            load()

    if home_dir:
        try:
            import wx

            wx.CallAfter(apply, str(home_dir))
        except Exception:
            pass
        return

    ssh = session.get("ssh")

    def resolve_and_apply():
        try:
            sftp = getattr(ssh, "sftp", None)
            path = sftp.normalize(".") if sftp is not None else ""
        except Exception:
            path = ""
        try:
            import wx

            wx.CallAfter(apply, str(path or ""))
        except Exception:
            pass

    Thread(target=resolve_and_apply, name="remote-home-resolve", daemon=True).start()


__all__ = ["initialize_remote_home"]
