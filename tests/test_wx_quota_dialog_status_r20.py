"""R20 connection-dialog quota status stays aligned with session policy."""
import pytest

from hpc_gui.config import storage
from hpc_gui.core.i18n import current_language, set_language, t
from hpc_gui.wx_connection_dialog import WxConnectionDialog

wx = pytest.importorskip("wx")
pytestmark = [pytest.mark.gui, pytest.mark.wx, pytest.mark.regression]


@pytest.mark.parametrize(
    "source,extra_sources,expected_key",
    [
        ({"consent": True}, [], "connection.quota_status_ready"),
        ({"consent": False}, [], "connection.quota_status_backend_required"),
        ({"backend_id": "lumi-quota"}, [], "connection.quota_runtime_unsupported"),
        ({"scope": "project"}, [], "connection.quota_runtime_unsupported"),
        ({}, [{"id": "home", "enabled": True, "consent": True,
               "backend_id": "nersc-showquota-json", "command_template": "showquota --json",
               "scope": "user"}], "connection.quota_runtime_unsupported"),
    ],
)
def test_wx_quota_dialog_status_matches_session_query_policy(
    tmp_path, monkeypatch, source, extra_sources, expected_key
):
    monkeypatch.setenv("HPC_GUI_CONFIG_ROOT", str(tmp_path / "config"))
    storage.save_config({"profiles": [], "settings": {}})
    original = current_language()
    set_language("en")
    app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    quota_source = {
        "id": "scratch",
        "enabled": True,
        "consent": True,
        "backend_id": "nersc-showquota-json",
        "command_template": "showquota --json",
        "scope": "user",
        "subject_template": "{user}",
        **source,
    }
    profile = {
        "name": "fixture",
        "host": "localhost",
        "username": "fixture-user",
        "provider_template": {
            "profile_id": "provider-fixture",
            "quota_sources": [quota_source, *extra_sources],
        },
        "system_template_source": {
            "kind": "plugin", "plugin_id": "fixture", "profile_id": "provider-fixture",
        },
    }
    dialog = WxConnectionDialog(frame, initial_profile=profile, mode="edit")
    try:
        assert dialog.quota_status_label.GetLabel() == t(expected_key)
        backend_ids = [
            dialog._quota_backend_ids[index]
            for index in range(len(dialog._quota_backend_ids))
        ]
        assert "nersc-showquota-json" in backend_ids
        assert app is not None
    finally:
        dialog.Destroy()
        frame.Destroy()
        wx.Yield()
        set_language(original)
