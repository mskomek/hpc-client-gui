"""Upload plan dialog placement, "1 file" wording and picker start folder."""

from __future__ import annotations

import os
from types import SimpleNamespace

import pytest

from hpc_gui.core.i18n import current_language, load_language
from hpc_gui.services.upload_plan import summarize_upload_plan
from hpc_gui.services.transfer_controller import TransferItem
from hpc_gui.wx_upload_picker import pick_upload_files
from hpc_gui.wx_upload_preflight import preflight_summary_text
from hpc_gui.wx_view_support import recentre_dialog_when_shown


@pytest.fixture
def english():
    previous = current_language()
    load_language("en")
    yield
    load_language(previous)


def _upload(name):
    return TransferItem(op="upload", src=f"/tmp/{name}", dst=f"/home/u/{name}")


def test_single_file_summary_is_singular(english):
    one = preflight_summary_text(summarize_upload_plan([_upload("a")], 2))
    two = preflight_summary_text(summarize_upload_plan([_upload("a"), _upload("b")], 2))

    assert one.startswith("1 file,")
    assert "1 files" not in one
    assert two.startswith("2 files,")


class _FileDialog:
    created = []

    def __init__(self, parent, message, **kwargs):
        self.kwargs = kwargs
        _FileDialog.created.append(self)

    def ShowModal(self):
        return self.result

    def GetPaths(self):
        return ["/home/u/a.txt"]

    def Destroy(self):
        self.destroyed = True


def _fake_wx(result):
    _FileDialog.result = result
    _FileDialog.created = []
    return SimpleNamespace(FileDialog=_FileDialog, FD_OPEN=1, FD_MULTIPLE=2, ID_OK=5)


def test_upload_picker_starts_in_home_folder():
    wx = _fake_wx(5)

    assert pick_upload_files(wx, None) == ("/home/u/a.txt",)
    dialog = _FileDialog.created[0]
    assert dialog.kwargs["defaultDir"] == os.path.expanduser("~")
    assert dialog.destroyed


def test_upload_picker_cancel_returns_none():
    assert pick_upload_files(_fake_wx(0), None) is None
    assert _FileDialog.created[0].destroyed


def test_files_and_directories_upload_use_home_picker():
    from hpc_gui import wx_local_files_mutations, wx_remote_files_operations

    assert wx_local_files_mutations.pick_upload_files is pick_upload_files
    assert wx_remote_files_operations.pick_upload_files is pick_upload_files


class _Dialog:
    def __init__(self):
        self.centred = 0

    def IsBeingDeleted(self):
        return False

    def CentreOnParent(self):
        self.centred += 1


def test_dialog_is_centred_again_once_shown():
    queued = []
    wx = SimpleNamespace(CallAfter=lambda fn, *a: queued.append((fn, a)), GetApp=lambda: object())
    dialog = _Dialog()

    recentre_dialog_when_shown(wx, dialog)
    assert dialog.centred == 1
    for fn, args in queued:
        fn(*args)

    assert dialog.centred == 2


def test_upload_preflight_dialog_uses_recentre(wx_app, monkeypatch):
    import wx

    from hpc_gui import wx_upload_preflight

    seen = []
    monkeypatch.setattr(wx_upload_preflight, "recentre_dialog_when_shown", lambda _wx, dlg: seen.append(dlg))
    frame = wx.Frame(None)
    try:
        dialog = wx_upload_preflight.create_upload_preflight(frame, [_upload("a")], 1)
        assert seen == [dialog]
        assert dialog._wx_upload_preflight_controls["summary"].GetLabel().startswith("1 file,")
        dialog.Destroy()
    finally:
        frame.Destroy()
