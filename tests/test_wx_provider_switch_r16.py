"""Provider selection must replace provider-owned data without losing profile identity."""
from copy import deepcopy

import pytest

from hpc_gui.config import storage
from hpc_gui.config.system_profile import GENERIC_SLURM_DEFAULTS, profile_system_settings
from hpc_gui.services.connection_profile_service import save_profile
from hpc_gui.wx_connection_dialog import WxConnectionDialog

wx = pytest.importorskip("wx")
pytestmark = [pytest.mark.gui, pytest.mark.wx, pytest.mark.regression]


@pytest.mark.parametrize("selection", ["generic", "user-template"])
def test_provider_switch_round_trip_clears_previous_provider(tmp_path, monkeypatch, selection):
    monkeypatch.setenv("HPC_GUI_CONFIG_ROOT", str(tmp_path / "config"))
    storage.save_config({"profiles": [], "settings": {}})
    provider = {"profile_id": "old-plugin", "requirements": {"project": {"required": True}},
                "storage": [{"id": "scratch", "path_template": "/old/{project}"}]}
    initial = {"name": "lab", "host": "loopback.invalid", "username": "fixture",
               "project": "old-project", "custom_profile_field": "preserve",
               "provider_template": deepcopy(provider),
               "system_template_source": {"kind": "plugin", "plugin_id": "fixture.old",
                                          "profile_id": "old-plugin"},
               "system": {**GENERIC_SLURM_DEFAULTS,
                          "sacct_job_command": "old-provider-job-details",
                          "provider_template": deepcopy(provider),
                          "future_system_field": "preserve"}}
    storage.upsert_profile(initial)
    before = storage.load_profiles()[0]
    app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    dialog = WxConnectionDialog(frame, initial_profile=before, mode="edit")
    target = dict(GENERIC_SLURM_DEFAULTS)
    if selection == "user-template":
        target["provider_template"] = {"profile_id": "new-local", "storage": []}
        target["sacct_job_command"] = "new-local-job-details"
    try:
        dialog._apply_system_template(target)
        collected = dialog._collect_profile()
        assert collected is not None
        saved = save_profile(collected, initial_profile=before, save_password=False)
        after = storage.load_profiles()[0]
        assert after == saved
        assert after["id"] == before["id"]
        assert after["custom_profile_field"] == "preserve"
        assert after["system"]["future_system_field"] == "preserve"
        assert after["system"]["sacct_job_command"] == target["sacct_job_command"]
        assert "system_template_source" not in after
        if selection == "generic":
            assert "provider_template" not in after
            assert "provider_template" not in after["system"]
            assert "provider_template" not in profile_system_settings(after)
        else:
            assert after["provider_template"]["profile_id"] == "new-local"
            assert after["system"]["provider_template"]["profile_id"] == "new-local"
        assert app is not None
    finally:
        dialog.Destroy()
        frame.Destroy()
        wx.Yield()
