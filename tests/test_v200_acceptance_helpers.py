"""Small regressions for the v2.0.0 wx acceptance fixes."""

from pathlib import PurePosixPath
from types import SimpleNamespace

from hpc_gui.services.transfer_conflict_policy import destination_path
from hpc_gui._wx_transfer_conflict import _folder
from hpc_gui.wx_label_utils import wx_mnemonic_text


def test_wx_label_helper_escapes_literal_ampersands():
    assert wx_mnemonic_text("İşler & Çıktılar") == "İşler && Çıktılar"


def test_remote_conflict_path_uses_posix_separators():
    remote_path = r"/home/user\results\out.txt"
    assert destination_path("upload", remote_path) == PurePosixPath("/home/user/results/out.txt")
    assert _folder(remote_path, local=False) == "/home/user/results"


def test_remote_home_prefers_profile_home_and_loads_panel(monkeypatch):
    from hpc_gui.wx_remote_home import initialize_remote_home

    calls = []
    panel = SimpleNamespace(_wx_remote_controls={
        "navigate": lambda path: calls.append(("navigate", path)),
        "load": lambda: calls.append(("load",)),
    })
    session = {"profile": {"home_dir": "/home/accept"}}
    state = {"session": session, "_embedded_remote_files_panel": panel}
    monkeypatch.setitem(__import__("sys").modules, "wx", SimpleNamespace(CallAfter=lambda cb, *a: cb(*a)))
    initialize_remote_home(state, None)
    assert calls == [("navigate", "/home/accept"), ("load",)]


def test_remote_home_resolves_sftp_home_off_thread(monkeypatch):
    from hpc_gui.wx_remote_home import initialize_remote_home

    calls = []
    panel = SimpleNamespace(_wx_remote_controls={
        "navigate": lambda path: calls.append(("navigate", path)),
        "load": lambda: calls.append(("load",)),
    })

    class Sftp:
        def normalize(self, path):
            assert path == "."
            return "/home/resolved"

    session = {"ssh": SimpleNamespace(sftp=Sftp()), "profile": {}}
    state = {"session": session, "_embedded_remote_files_panel": panel}
    monkeypatch.setitem(__import__("sys").modules, "wx", SimpleNamespace(CallAfter=lambda cb, *a: cb(*a)))
    initialize_remote_home(state, None)
    import time

    deadline = time.monotonic() + 2
    while not calls and time.monotonic() < deadline:
        time.sleep(0.01)
    assert calls == [("navigate", "/home/resolved"), ("load",)]
