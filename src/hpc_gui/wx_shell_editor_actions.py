"""Session-pinned editor actions for the wx shell."""
from __future__ import annotations

from pathlib import Path, PurePosixPath
import shlex
from hpc_gui.core.i18n import t


def _editor_session_key(session_state):
    """Pinned connection identity for remote editor documents.

    W26 (HPC-W06-EDIT-012/016): a remote document records this key at open;
    saves compare it against the live session so a connection/profile switch
    can never redirect Save to the wrong host/path.
    """
    try:
        session = (session_state or {}).get("session") or {}
        profile = session.get("profile") or {}
        parts = (
            str(session.get("profile_name") or profile.get("name") or ""),
            str(profile.get("host") or ""),
            str(profile.get("port") or ""),
            str(profile.get("username") or ""),
        )
        key = "|".join(parts)
        return key if any(parts) else ""
    except Exception:
        return ""


def _editor_action_factory(session_state):
    # HPC-W06-XFER-018 explicit remote-save conflict policy: remote saves are
    # last-writer-wins.  The backend offers no versioned compare-and-swap, so
    # a remote document changed externally since it was opened is overwritten
    # without detection.  Users must re-open before editing when another
    # writer may be active.  Failed saves keep the document dirty/recoverable;
    # Save As to an existing remote target prompts via `target_exists`.
    def callbacks(document):
        owner = session_state.get("session")
        generation = session_state.get("generation")
        session = owner or {}
        files = session.get("files")
        slurm = session.get("slurm")
        ssh = session.get("ssh")
        operation = {"owner_started": False}

        def require_current_owner():
            if (owner is None or session_state.get("session") is not owner
                    or session_state.get("generation") != generation):
                raise RuntimeError(t("editor.session_changed_reopen"))

        def _require_pinned_session(document):
            require_current_owner()
            # HPC-W06-EDIT-016: a remote document pinned to a previous
            # connection must not save through the new session.  Refuse
            # visibly so the user re-opens from the current connection.
            try:
                pinned = str(getattr(document, "session_key", "") or "")
            except Exception:
                pinned = ""
            if pinned and not getattr(document, "is_local", True):
                current = _editor_session_key(session_state)
                if current and current != pinned:
                    message = t("editor.session_changed_reopen")
                    if not message or message.startswith("[editor.session_changed_reopen]"):
                        message = (
                            "Connection changed since this file was opened. "
                            "Re-open it from the current connection before saving "
                            "to avoid writing to the wrong host."
                        )
                    raise RuntimeError(message)
            return True

        def _start_owner_operation(document):
            if not operation["owner_started"]:
                _require_pinned_session(document)
                operation["owner_started"] = True

        def save_remote(path, content):
            _start_owner_operation(document)
            if not files:
                raise RuntimeError(t("editor.remote_file_service_unavailable"))
            writer = getattr(files, "write_text_document", None)
            if callable(writer):
                writer(path, content, getattr(document, "encoding", "utf-8"))
            else:
                files.write_text(path, content)

        def submit(current):
            _start_owner_operation(current)
            if not current.path:
                raise RuntimeError(t("editor.document_path_required"))
            if not slurm or not callable(getattr(slurm, "sbatch", None)):
                raise RuntimeError(t("editor.slurm_unavailable"))
            # W30 CTRL-001/002: validate required fields before sending and
            # require confirmed scheduler acceptance/job ID. Template
            # partition/account rules come from provider config, never
            # hardcoded values.
            from hpc_gui.services.job_submit_cancel import (
                submit_result_status,
                validate_submit_request,
            )

            try:
                _profile = (session_state.get("session") or {}).get("profile") or {}
                _prov = _profile.get("provider_template") if isinstance(_profile, dict) else None
                _prov_cfg = _prov if isinstance(_prov, dict) else (_profile if isinstance(_profile, dict) else None)
            except Exception:
                _prov_cfg = None
            _content = getattr(current, "content", None)
            _errors = validate_submit_request(
                str(current.path),
                _content if isinstance(_content, str) else None,
                provider_config=_prov_cfg if isinstance(_content, str) else None,
            )
            if _errors:
                raise RuntimeError("Submission validation failed: " + "; ".join(_errors))
            if current.is_local:
                if not files:
                    raise RuntimeError(t("editor.upload_or_slurm_unavailable"))
                remote_path = str(PurePosixPath("~") / Path(current.path).name)
                files.upload(current.path, remote_path)
                _require_pinned_session(current)
                _output = slurm.sbatch(remote_path)
            else:
                _output = slurm.sbatch(current.path)
            _status, _detail = submit_result_status(str(_output or ""))
            if _status != "SUCCESS":
                raise RuntimeError(f"Submission failed: {_detail}")
            return _output

        def target_exists(path):
            _require_pinned_session(document)
            return files.exists(path)

        def run(current):
            _start_owner_operation(current)
            if not current.path:
                raise RuntimeError(t("editor.document_path_required"))
            if not ssh:
                raise RuntimeError(t("editor.ssh_unavailable"))
            path = current.path
            if current.is_local:
                if not files:
                    raise RuntimeError(t("editor.upload_or_ssh_unavailable"))
                path = str(PurePosixPath("~") / Path(current.path).name)
                files.upload(current.path, path)
                _require_pinned_session(current)
            runner = session_state.get("run_shell_in_terminal_owned")
            if runner:
                runner([path], owner, generation)
            else:
                # A legacy unscoped runner may resolve a replacement session.
                # Use the captured SSH transport instead of delegating to it.
                ssh.send_shell_text(f"bash -- {shlex.quote(path)}\n")

        profile_data = session.get("profile") or {}
        provider_data = profile_data.get("provider_template")
        provider_data = dict(provider_data) if isinstance(provider_data, dict) else {}
        provider_data["account"] = profile_data.get("account") or provider_data.get("account", "")
        return {
            "template_context": {"provider_template": provider_data,
                                 "provider": str(provider_data.get("id") or provider_data.get("name") or ""),
                                 "profile": str(session.get("profile_name") or profile_data.get("name") or ""),
                                 "session_key": _editor_session_key(session_state)},
            "save_remote": save_remote if files else None,
            "target_exists": target_exists if files and callable(getattr(files, "exists", None)) else None,
            "on_submit": submit,
            "on_run": run,
        }

    return callbacks


