"""Native Directories/Logs language and owner-lifecycle regressions."""

import pytest

wx = pytest.importorskip("wx")


@pytest.mark.gui
@pytest.mark.wx
@pytest.mark.regression
@pytest.mark.parametrize("languages", [("en", "tr", "en"), ("tr", "en", "tr")])
def test_directories_language_switch_preserves_paths_and_backend(wx_app, languages):
    from hpc_gui.core import i18n
    from hpc_gui.wx_directories_view import build_directories_panel

    original_language = i18n.current_language()
    i18n.set_language(languages[0])
    parent = wx.Frame(None)
    backend = object()
    session_state = {
        "session": {
            "cfg": {
                "username": "fixture",
                "system_settings": {"scratch_dir": "/scratch", "home_dir": "/home"},
            },
            "files": backend,
        }
    }
    before = set(i18n._LANGUAGE_LISTENERS)
    host = build_directories_panel(
        parent,
        session_state=session_state,
        loader=lambda _path: (),
        operation=lambda *_args: None,
    )
    host.Show()
    parent.Show()
    models = host._wx_dirs_models
    controls = host._wx_dirs_controls
    models["scratch"].navigate("/scratch/edited")
    models["home"].navigate("/home/edited")
    controls["scratch"]._wx_remote_controls["path"].SetValue("/scratch/edited")
    controls["home"]._wx_remote_controls["path"].SetValue("/home/edited")
    listeners = set(i18n._LANGUAGE_LISTENERS) - before
    assert listeners

    try:
        for language in languages[1:]:
            i18n.set_language(language)
            wx.Yield()
            assert controls["scratch_label"].GetLabel() == (
                f"{i18n.t('ftp.scratch')} — /scratch/edited"
            )
            assert controls["home_label"].GetLabel() == (
                f"{i18n.t('ftp.home')} — /home/edited"
            )
            assert models["scratch"].current_path == "/scratch/edited"
            assert models["home"].current_path == "/home/edited"
            assert session_state["session"]["files"] is backend
        assert host._wx_dirs_state["closed"] is False
    finally:
        parent.Destroy()
        for _ in range(3):
            wx_app.ProcessPendingEvents()
            wx.YieldIfNeeded()
        i18n.set_language(original_language)
    assert host._wx_dirs_state["closed"] is True
    assert not (listeners & i18n._LANGUAGE_LISTENERS)


@pytest.mark.gui
@pytest.mark.wx
@pytest.mark.regression
def test_embedded_logs_releases_language_listener_when_parent_is_destroyed(
    wx_app, tmp_path
):
    from hpc_gui.core import i18n
    from hpc_gui.wx_logs import WxLogsModel
    from hpc_gui.wx_logs_view import build_logs_panel

    original_language = i18n.current_language()
    i18n.set_language("en")
    log_file = tmp_path / "app.log"
    log_file.write_text("fixture log line\n", encoding="utf-8")
    parent = wx.Frame(None)
    host = build_logs_panel(parent, model=WxLogsModel(log_file))
    listener = host._wx_logs_refresh_labels
    assert listener in i18n._LANGUAGE_LISTENERS

    parent.Destroy()
    for _ in range(3):
        wx_app.ProcessPendingEvents()
        wx.YieldIfNeeded()
    assert listener not in i18n._LANGUAGE_LISTENERS
    i18n.set_language(original_language)


@pytest.mark.gui
@pytest.mark.wx
@pytest.mark.regression
def test_queued_callback_rechecks_owner_before_running(wx_app, monkeypatch):
    from hpc_gui.wx_view_support import call_after_if_alive

    owner = wx.Frame(None)
    pending = []
    calls = []
    state = {"alive": True}
    monkeypatch.setattr(wx, "CallAfter", lambda callback: pending.append(callback))
    assert call_after_if_alive(
        wx, owner, calls.append, "ran", alive=lambda: state["alive"]
    )
    assert len(pending) == 1

    owner.Destroy()
    state["alive"] = False
    pending.pop()()
    assert calls == []
