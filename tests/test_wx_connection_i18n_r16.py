"""Connection editor must retranslate native controls without changing profile data."""
from pathlib import Path

import pytest

from hpc_gui.config import storage
from hpc_gui.core.i18n import current_language, set_language, t
from hpc_gui.wx_connection_dialog import WxConnectionDialog

wx = pytest.importorskip("wx")
pytestmark = [pytest.mark.gui, pytest.mark.wx, pytest.mark.regression]


def _descendants(window):
    for child in window.GetChildren():
        yield child
        yield from _descendants(child)


@pytest.mark.parametrize("backend", ["", "nersc-showquota-json", "fixture-unsupported"])
@pytest.mark.parametrize("languages", [("en", "tr", "en"), ("tr", "en", "tr")])
def test_live_connection_dialog_translation_preserves_data(tmp_path, monkeypatch, backend, languages):
    monkeypatch.setenv("HPC_GUI_CONFIG_ROOT", str(tmp_path / "config"))
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    storage.save_config({"profiles": [], "settings": {}})
    original = current_language()
    set_language(languages[0])
    app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    dialog = WxConnectionDialog(frame, initial_profile={
        "name": "fixture", "host": "localhost", "username": "test",
        "system_template_source": {"kind": "plugin", "plugin_id": "fixture", "profile_id": "fixture"},
        "provider_template": {"profile_id": "fixture", "quota_sources": [{
            "id": "q", "enabled": False, "consent": False, "backend_id": backend,
            "command_template": "showquota --json", "scope": "user",
        }]},
    }, mode="edit")
    try:
        dialog.host_ctrl.SetValue("edited-host")
        dialog.cb_host_key_policy.SetSelection(1)
        dialog.cb_jump_host_key_policy.SetSelection(1)
        dialog.quota_scope_ctrl.SetValue("project")
        dialog.quota_subject_ctrl.SetValue("{project}")
        dialog.project_ctrl.SetValue("unsaved-project")
        dialog._set_cluster_visible(True)
        dialog._set_advanced_visible(True)
        for lang in languages[1:]:
            set_language(lang)
            wx.Yield()
            assert dialog.host_ctrl.GetHint() == t("login.host")
            assert dialog.quota_backend_choice.GetString(0) == t("connection.quota_status_unconfigured")
            assert dialog.cb_host_key_policy.GetStringSelection() == t("connection.host_key_strict")
            assert dialog.cb_jump_host_key_policy.GetStringSelection() == t("connection.host_key_strict")
            assert dialog.cb_jump_enabled.GetLabel() == t("connection.jump_enable")
            assert dialog.cb_x11.GetLabel() == t("login.x11_enable")
            labels = [c.GetLabel() for c in _descendants(dialog.dlg)
                      if isinstance(c, (wx.StaticText, wx.StaticBox))]
            for key in ("connection.profile_section", "connection.auth_section",
                        "connection.quota_settings", "connection.ssh_group",
                        "connection.transfers_group", "login.host"):
                assert t(key) in labels, key
            profile = dialog._collect_profile()
            assert profile["host"] == "edited-host"
            assert profile["project"] == "unsaved-project"
            assert profile["host_key_policy"] == "strict"
            assert profile["jump_host"]["host_key_policy"] == "strict"
            source = profile["provider_template"]["quota_sources"][0]
            assert source["backend_id"] == backend
            assert source["scope"] == "project"
            assert source["subject_template"] == "{project}"
        assert app is not None
    finally:
        dialog.Destroy()
        frame.Destroy()
        wx.Yield()
        set_language(original)
