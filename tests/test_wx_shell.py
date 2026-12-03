from pathlib import Path
import threading

import pytest

wx = pytest.importorskip("wx")
import hpc_gui.wx_shell as wx_shell


@pytest.mark.audit
def test_wx_shell_is_optional_and_has_migration_entrypoint():
    source = "".join(path.read_text(encoding="utf-8") for path in Path("src/hpc_gui").glob("wx_shell*.py"))
    assert "import wx" in source and "from PySide6" not in source
    assert "--wx" in Path("src/hpc_gui/__main__.py").read_text(encoding="utf-8")


@pytest.mark.audit
def test_wx_shell_uses_shared_commands_and_responsive_start_size():
    source = "".join(path.read_text(encoding="utf-8") for path in Path("src/hpc_gui").glob("wx_shell*.py"))
    # Spec §3: recommended default 1440×900, min 1280×760 (accept legacy 960×640 for backward compat)
    assert "COMMAND_REGISTRY" in source and "shell_sizes(" in source
    assert "TaskBarIcon" in source and "lifecycle.shutdown" in source


@pytest.mark.audit
def test_wx_shell_dispatches_core_views():
    root = Path("src/hpc_gui")
    source_files = list(root.glob("wx_shell*.py")) + [
        root / "wx_directories_view.py",
        root / "wx_shell_files.py",
    ]
    source = "".join(path.read_text(encoding="utf-8") for path in source_files)
    assert 'command_id == "NAV-FILES"' in source
    assert '"open_editor_new_window": lambda path: open_local(path, True)' in source
    assert "def _read_text(path)" in source and "files.read_text(path)" in source
    assert "manager.open_primary" in source
    assert '"upload": upload_local' in source and "_start_file_transfers" in source
    assert "_editor_action_factory" in source and "current.is_local" in source
    assert 'command_id == "NAV-EDITOR"' in source
    assert 'command_id == "NAV-JOBS"' in source
    assert "show_jobs(" in source and "lifecycle=lifecycle" in source and '"list_jobs": list_jobs' in source
    assert "show_connection(parent, **_conn)" in source
    assert "cleanup = ssh.close" in source
    assert "lifecycle.register_cleanup(cleanup, worker_safe=True)" in source
    assert 'session_state["_ssh_cleanup_registration"] = (session, cleanup)' in source
    assert "def save_remote(path, content)" in source and "files.write_text(path, content)" in source
    assert "send_shell_text" in source
    assert "slurm.squeue" in source and "slurm.scontrol_show_job" in source
    assert "files.read_text" in source and "return slurm.scancel(job_id)" in source
    assert 'command_id == "NAV-DIRECTORIES"' in source
    assert "loader=files.iterdir_entries" in source and '"read_text": read_text' in source
    assert '"operation": remote_operation' in source and "files.remove(remote_path, recursive=True)" in source
    assert "files.rename(paths[0], destination)" in source
    assert "files.copy if action == \"copy\" else files.move" in source
    assert "prepare_download(session_state, lifecycle" in source and "_start_file_transfers" in source
    assert "prepare_upload(session_state, lifecycle" in source and "_start_file_transfers" in source
    assert "files.mkdir(destination)" in source
    assert 'command_id == "NAV-TERMINAL"' in source
    assert 'session_owner=session' in source and 'session_generation=current_state.get("generation")' in source
    # New shell uses menu_items + t("menu.settings") not old command_items/settings_btn
    assert ("menu_items" in source and 't("menu.settings")' in source) or ("command_items" in source and "settings_btn.SetLabel" in source)
    assert "lifecycle.register_cleanup(destroy_tray)" in source and "def destroy_tray" in source


@pytest.mark.integration
@pytest.mark.wx
def test_wx_shell_exposes_directories_and_remote_files_pages():
    app = wx.GetApp() or wx.App(False)
    frame, _lifecycle, state = wx_shell.create_shell_frame(
        app, defer_terminal_webview=True
    )
    try:
        pages = frame._wx_shell_controls["pages"]
        notebook = frame._wx_shell_controls["notebook"]
        for command_id in ("NAV-DIRECTORIES", "NAV-FILES"):
            page = pages[command_id]["page"]
            assert notebook.FindPage(page) >= 0
    finally:
        try:
            frame.Close()
        except Exception:
            pass
        for _ in range(3):
            wx.Yield()
        try:
            if not frame.IsBeingDeleted():
                frame.Destroy()
        except Exception:
            pass
        for _ in range(3):
            wx.Yield()


@pytest.mark.integration
@pytest.mark.wx
@pytest.mark.semantic
def test_wx_batch_shell_keeps_selection_order_and_quotes_paths(monkeypatch):
    from hpc_gui.wx_shell_terminal import _run_shell_in_terminal
    import hpc_gui.wx_terminal as terminal

    app = wx.GetApp() or wx.App(False)
    frame = wx.Frame(None)
    sent = []

    class Ssh:
        def send_shell_text(self, text):
            sent.append(text)

    class Lifecycle:
        def register_cleanup(self, _callback, **_kwargs):
            pass

    shown = []
    monkeypatch.setattr(terminal, "show_terminal", lambda *args, **kwargs: shown.append(args))
    state = {"session": {"ssh": Ssh()}}
    try:
        _run_shell_in_terminal(
            state, frame, Lifecycle(), ["/remote/Z name.sh", "/remote/a.sh"]
        )
        assert sent == ["bash -- '/remote/Z name.sh'\nbash -- /remote/a.sh\n"]
        assert shown and shown[0][0] is frame
    finally:
        frame.Destroy()
        app.ProcessPendingEvents()


@pytest.mark.integration
@pytest.mark.wx
@pytest.mark.semantic
def test_wx_remote_directory_actions_and_script_submission_use_live_session():
    from hpc_gui.wx_shell import _remote_files_callbacks

    class Files:
        def __init__(self):
            self.calls = []

        def move(self, source, target):
            self.calls.append(("move", source, target))

        def mkdir(self, path):
            self.calls.append(("mkdir", path))

    class Slurm:
        def sbatch(self, path):
            assert path == "/scratch/job.sbatch"
            return "Submitted batch job 12345"

    class Lifecycle:
        def register_cleanup(self, _callback, **_kwargs):
            pass

    files = Files()
    state = {"session": {"files": files, "slurm": Slurm()}}
    callbacks = _remote_files_callbacks(state, None, Lifecycle())

    callbacks["operation"]("move", ["/scratch/result.out"], "/home/archive")
    callbacks["operation"]("new_folder", [], "/home/archive/new")
    result = callbacks["submit_slurm"]("/scratch/job.sbatch")

    assert files.calls == [
        ("move", "/scratch/result.out", "/home/archive/result.out"),
        ("mkdir", "/home/archive/new"),
    ]
    assert result == "Submitted batch job 12345"


@pytest.mark.integration
@pytest.mark.wx
@pytest.mark.semantic
def test_directories_default_download_uses_transfer_queue(monkeypatch, tmp_path):
    from hpc_gui import wx_directories_view, wx_remote_files_view, wx_shell_file_transfer

    app = wx.GetApp() or wx.App(False)
    frame = wx.Frame(None)
    captured = {}

    class Files:
        pass

    files = Files()
    state = {"session": {"files": files, "cfg": {"username": "alice"}}}

    def fake_remote_panel(parent, **kwargs):
        captured["operation"] = kwargs["operation"]
        return wx.Panel(parent)

    started = []
    monkeypatch.setattr(wx_remote_files_view, "build_remote_files_panel", fake_remote_panel)
    monkeypatch.setattr(wx_shell_file_transfer, "_start_file_transfers", lambda *args, **kwargs: started.append((args, kwargs)))

    try:
        wx_directories_view.build_directories_panel(frame, session_state=state)
        captured["operation"]("download", ("/remote/İş sonuç.txt",), str(tmp_path))
        item = started[0][0][2][0]
        assert (item.op, item.src, item.dst) == (
            "download",
            "/remote/İş sonuç.txt",
            str(tmp_path / "İş sonuç.txt"),
        )
    finally:
        frame.Destroy()
        app.ProcessPendingEvents()


@pytest.mark.integration
@pytest.mark.wx
@pytest.mark.semantic
@pytest.mark.concurrency
def test_wx_shell_remote_operation_keeps_session_snapshot(monkeypatch):
    from hpc_gui.wx_shell import _remote_files_callbacks
    import hpc_gui.wx_remote_files_view as remote_view

    class Files:
        def __init__(self, name):
            self.name = name
            self.calls = []
            self.started = threading.Event()
            self.release = threading.Event()

        def iterdir_entries(self, _path):
            return ()

        def read_text(self, _path):
            return ""

        def move(self, source, destination):
            self.calls.append((self.name, source, destination))
            self.started.set()
            self.release.wait(2)

    class Slurm:
        pass

    class Lifecycle:
        def register_cleanup(self, _callback):
            pass

    first, second = Files("A"), Files("B")
    state = {"session": {"files": first, "slurm": Slurm()}}
    captured = []
    # NAV-DIRECTORIES now opens the Directories view; the session-snapshot contract
    # under test belongs to the remote-files callbacks, so exercise them directly.
    monkeypatch.setattr(remote_view, "show_remote_files", lambda *args, **kwargs: captured.append(kwargs))
    captured.append(_remote_files_callbacks(state, None, Lifecycle()))
    operation = captured[-1]["operation"]
    worker = threading.Thread(target=operation, args=("move", ("/a",), "/b"))
    worker.start()
    assert first.started.wait(2)
    state["session"] = {"files": second, "slurm": Slurm()}
    first.release.set()
    worker.join(2)
    assert first.calls == [("A", "/a", "/b/a")]
    assert second.calls == []
