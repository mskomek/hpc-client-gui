"""Open a remote path typed in the embedded Script Editor header."""
from __future__ import annotations

from threading import Thread

from hpc_gui.core.i18n import t
from hpc_gui.wx_shell_editor_actions import _editor_session_key


def _read_remote_document(files, path):
    reader = getattr(files, "read_text_document", None)
    if callable(reader):
        content, encoding = reader(path)
        return content, encoding or "utf-8"
    reader = getattr(files, "read_text_for_edit", None) or files.read_text
    return reader(path), "utf-8"


def editor_open_callback(session_state, *, wx_module=None, start_worker=None):
    """Return the embedded editor's ``on_open(path)`` callback.

    The read runs off the GUI thread with the session that was current when
    the user pressed Open; a connection switch or a newer open request makes
    the result stale, so it is never loaded into the editor.
    """

    def default_start(target):
        Thread(target=target, daemon=True).start()

    run_worker = start_worker or default_start

    def on_open(path):
        path = str(path or "").strip()
        if not path:
            raise RuntimeError(t("editor.document_path_required"))
        owner = session_state.get("session")
        generation = session_state.get("generation")
        files = (owner or {}).get("files")
        if not files:
            raise RuntimeError(t("editor.remote_file_service_unavailable"))
        host = session_state.get("_embedded_editor_panel")
        load = getattr(host, "_wx_editor_load_document", None)
        if not callable(load):
            raise RuntimeError(t("editor.remote_file_service_unavailable"))
        begin = getattr(host, "_wx_editor_begin_open_request", None)
        request_seq = begin() if callable(begin) else None
        profile = (owner or {}).get("profile") or {}
        provider = profile.get("provider_template") if isinstance(profile, dict) else None
        identity = {
            "provider": str(provider.get("name") or "") if isinstance(provider, dict) else "",
            "profile": str((owner or {}).get("profile_name") or profile.get("name") or ""),
            "session_key": _editor_session_key(session_state),
        }
        status = (getattr(host, "_wx_editor_controls", None) or {}).get("status")
        wx = wx_module
        if wx is None:
            import wx

        def deliver(callback, *args):
            from hpc_gui.wx_view_support import call_after_if_alive

            call_after_if_alive(wx, host, callback, *args)

        def finish(result, error):
            if (session_state.get("session") is not owner
                    or session_state.get("generation") != generation):
                error = RuntimeError(t("editor.session_changed_reopen"))
            if error is not None:
                if status is not None:
                    status.SetLabel(f"{path}: {error}")
                return
            content, encoding = result
            load(path, content, is_local=False, encoding=encoding, request_seq=request_seq, **identity)

        def worker():
            try:
                result = _read_remote_document(files, path)
            except Exception as error:  # reported in the editor status line
                deliver(finish, None, error)
                return
            deliver(finish, result, None)

        if status is not None:
            status.SetLabel(t("editor.opening_path").replace("{path}", path))
        run_worker(worker)

    return on_open


__all__ = ["editor_open_callback"]
