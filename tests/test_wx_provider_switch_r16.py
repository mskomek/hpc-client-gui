"""Provider selection must replace provider-owned data without losing profile identity."""
from copy import deepcopy
from types import SimpleNamespace

import pytest

from hpc_gui.config import storage
from hpc_gui.config.system_profile import GENERIC_SLURM_DEFAULTS, profile_system_settings
from hpc_gui.services.connection_profile_service import save_profile
from hpc_gui.wx_connection_dialog import WxConnectionDialog
from hpc_gui import wx_connection_dialog_templates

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


def test_provider_menu_events_apply_plugin_metadata_then_clear_on_generic(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("HPC_GUI_CONFIG_ROOT", str(tmp_path / "config"))
    storage.save_config({"profiles": [], "settings": {}})
    old = {"profile_id": "old", "storage": [{"id": "old-scratch"}]}
    initial = {
        "name": "lab",
        "host": "loopback.invalid",
        "username": "fixture",
        "project": "project-01",
        "account": "account-01",
        "provider_template": old,
        "system": {**GENERIC_SLURM_DEFAULTS, "provider_template": old},
    }
    storage.upsert_profile(initial)
    before = storage.load_profiles()[0]
    structured = {
        "profile_id": "fixture-plugin",
        "requirements": {"project": {"required": True}, "account": {"required": True}},
        "storage": [{"id": "scratch", "path_template": "/work/{project}"}],
    }
    local_template = {
        "profile_id": "fixture-user",
        "requirements": {"account": {"required": True}},
        "storage": [{"id": "local-scratch", "path_template": "/local/{account}"}],
    }
    plugin = SimpleNamespace(
        settings={"name": "Plugin Fixture", "squeue_command": "plugin-squeue"},
        provenance={"kind": "plugin", "plugin_id": "fixture.plugin", "profile_id": "fixture-plugin"},
        structured=structured,
    )
    monkeypatch.setattr(
        wx_connection_dialog_templates,
        "builtin_system_template_groups",
        lambda: {"Fixtures": [{"name": "Generic Fixture", "squeue_command": "generic-squeue"}]},
    )
    monkeypatch.setattr(
        wx_connection_dialog_templates,
        "installed_cluster_template_groups",
        lambda: {"Plugin Fixture": [plugin]},
    )
    monkeypatch.setattr(
        wx_connection_dialog_templates,
        "load_user_system_templates",
        lambda: [
            {
                "name": "User Fixture",
                "squeue_command": "user-squeue",
                "provider_template": local_template,
            }
        ],
    )
    app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    dialog = WxConnectionDialog(frame, initial_profile=before, mode="edit")
    real_dialog = dialog.dlg

    class _MenuEventDispatcher:
        def __init__(self, target: str) -> None:
            self.target = target
            self.real_dialog = real_dialog
            self.handlers = {}

        def __getattr__(self, name):
            return getattr(self.real_dialog, name)

        def Bind(self, event_type, handler, item):
            self.handlers[item.GetId()] = handler

        def PopupMenu(self, menu, _position):
            def find(items):
                for item in items:
                    if item.GetItemLabelText() == self.target:
                        return item
                    child = item.GetSubMenu()
                    if child is not None:
                        found = find(child.GetMenuItems())
                        if found is not None:
                            return found
                return None

            selected = find(menu.GetMenuItems())
            assert selected is not None
            self.handlers[selected.GetId()](None)

    try:
        dialog.dlg = _MenuEventDispatcher("Plugin Fixture")
        dialog._on_show_templates_menu(None)
        collected = dialog._collect_profile()
        assert collected is not None
        saved = save_profile(collected, initial_profile=before, save_password=False)
        after_plugin = storage.load_profiles()[0]
        assert after_plugin == saved
        assert after_plugin["provider_template"] == structured
        assert after_plugin["system"]["provider_template"] == structured
        assert after_plugin["system_template_source"] == plugin.provenance

        dialog.dlg = _MenuEventDispatcher("User Fixture")
        dialog._on_show_templates_menu(None)
        collected = dialog._collect_profile()
        assert collected is not None
        saved = save_profile(collected, initial_profile=after_plugin, save_password=False)
        after_user = storage.load_profiles()[0]
        assert after_user == saved
        assert after_user["provider_template"] == local_template
        assert "system_template_source" not in after_user

        dialog.dlg = _MenuEventDispatcher("Generic Fixture")
        dialog._on_show_templates_menu(None)
        collected = dialog._collect_profile()
        assert collected is not None
        saved = save_profile(collected, initial_profile=after_user, save_password=False)
        after_generic = storage.load_profiles()[0]
        assert after_generic == saved
        assert "provider_template" not in after_generic
        assert "provider_template" not in after_generic["system"]
        assert "system_template_source" not in after_generic
        assert after_generic["system"]["squeue_command"] == "generic-squeue"
        assert app is not None
    finally:
        dialog.Destroy()
        frame.Destroy()
        wx.Yield()
