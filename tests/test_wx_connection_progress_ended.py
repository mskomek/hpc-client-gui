"""Connection progress text tracks the session and the UI language (F17/F22)."""

from __future__ import annotations

from types import SimpleNamespace

from hpc_gui.wx_connection_progress import ConnectionProgressView


class _Text:
    def __init__(self):
        self.label = ""
        self.value = ""

    def SetLabel(self, label):
        self.label = label

    def SetValue(self, value):
        self.value = value

    def ShowPosition(self, _pos):
        pass

    def GetLastPosition(self):
        return 0


def _view():
    view = ConnectionProgressView.__new__(ConnectionProgressView)
    view.wx = SimpleNamespace(CallAfter=lambda fn, *a: fn(*a), GetApp=lambda: object())
    view.parent = SimpleNamespace(IsBeingDeleted=lambda: False)
    view._closed = False
    view.history = []
    view._history_keys = []
    view._stage_key = None
    view.value = 0
    view.stage = _Text()
    view.bar = _Text()
    view.log = _Text()
    return view


def test_completed_connection_stage_is_replaced_when_session_ends():
    view = _view()
    view.set_stage("Connected; SFTP is ready.", 100)

    view.mark_ended("Connection failed")

    assert view.stage.label == "Connection failed"
    assert view.bar.value == 0


def test_failed_attempt_keeps_worker_stage():
    view = _view()
    view.set_stage("SSH handshake and authentication in progress…", 48)
    view.set_stage("Connection failed", None)

    view.mark_ended("Disconnected")

    assert view.stage.label == "Connection failed"


def test_stage_and_history_follow_language_switch():
    from hpc_gui.core.i18n import current_language, load_language, t

    previous = current_language()
    view = _view()
    try:
        load_language("en")
        view.set_stage(t("connection.progress_network"), 24)
        view.set_stage(t("connection.progress_ready"), 100)
        view.set_stage("server says hi")
        load_language("tr")
        view.refresh_language()

        assert view.stage.label == "server says hi"
        assert view.history == [t("connection.progress_network"), t("connection.progress_ready"), "server says hi"]
        assert view.log.value.splitlines()[1] == t("connection.progress_ready")
        assert t("connection.progress_ready") != "Connected; SFTP is ready."
    finally:
        load_language(previous)


def test_known_stage_label_is_retranslated():
    from hpc_gui.core.i18n import current_language, load_language, t

    previous = current_language()
    view = _view()
    try:
        load_language("en")
        view.set_stage(t("connection.progress_ready"), 100)
        load_language("tr")
        view.refresh_language()
        assert view.stage.label == t("connection.progress_ready")
    finally:
        load_language(previous)
