"""The embedded Script Editor's Open button reads the typed remote path (F19)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from hpc_gui.core.i18n import t
from hpc_gui.wx_shell_editor_open import editor_open_callback


class _Label:
    def __init__(self) -> None:
        self.text = ""

    def SetLabel(self, text: str) -> None:
        self.text = text


class _Files:
    def __init__(self, documents) -> None:
        self.documents = documents

    def read_text_document(self, path):
        if path not in self.documents:
            raise FileNotFoundError(2, "No such file", path)
        return self.documents[path], "utf-8"


def _setup(documents):
    loaded = []
    status = _Label()
    host = SimpleNamespace(
        _wx_editor_controls={"status": status},
        _wx_editor_load_document=lambda path, content, **kw: loaded.append((path, content, kw)),
        _wx_editor_begin_open_request=lambda: 7,
        IsBeingDeleted=lambda: False,
    )
    session = {"files": _Files(documents), "profile": {"name": "p", "host": "h"}, "profile_name": "p"}
    state = {"session": session, "generation": 1, "_embedded_editor_panel": host}
    workers = []
    fake_wx = SimpleNamespace(CallAfter=lambda fn, *a: fn(*a), GetApp=lambda: object())
    on_open = editor_open_callback(state, wx_module=fake_wx, start_worker=workers.append)
    return state, on_open, workers, loaded, status


def test_open_loads_remote_file_into_embedded_editor():
    state, on_open, workers, loaded, status = _setup({"/home/u/job.sh": "#!/bin/bash\necho hi\n"})

    on_open("  /home/u/job.sh ")
    assert loaded == [] and len(workers) == 1
    workers[0]()

    assert len(loaded) == 1
    path, content, kwargs = loaded[0]
    assert (path, content) == ("/home/u/job.sh", "#!/bin/bash\necho hi\n")
    assert kwargs["is_local"] is False and kwargs["request_seq"] == 7
    assert kwargs["session_key"]


def test_missing_remote_file_is_reported_in_status():
    _state, on_open, workers, loaded, status = _setup({})

    on_open("/nope.sh")
    workers[0]()

    assert loaded == []
    assert "/nope.sh" in status.text and "No such file" in status.text


def test_result_from_replaced_session_is_not_loaded():
    state, on_open, workers, loaded, status = _setup({"/a.sh": "x"})

    on_open("/a.sh")
    state["generation"] = 2
    workers[0]()

    assert loaded == []
    assert t("editor.session_changed_reopen") in status.text


@pytest.mark.parametrize("path", ["", "   "])
def test_empty_path_is_refused(path):
    _state, on_open, workers, _loaded, _status = _setup({})

    with pytest.raises(RuntimeError, match=t("editor.document_path_required")):
        on_open(path)
    assert workers == []


@pytest.mark.gui
@pytest.mark.wx
def test_embedded_editor_open_button_enabled_with_wired_callback(wx_app):
    wx = pytest.importorskip("wx")
    from hpc_gui.wx_editor_view import build_editor_panel

    frame = wx.Frame(None)
    try:
        state = {"session": None}
        panel = build_editor_panel(frame, on_open=editor_open_callback(state))
        assert panel._wx_editor_header["open"].IsEnabled()
    finally:
        frame.Destroy()
