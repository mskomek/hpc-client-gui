"""Trusted X11 settings + dialog wiring (piece 8)."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from hpc_gui.wx_settings import (  # noqa: E402
    GLOBAL_KEYS,
    LIVE_APPLY_KEYS,
    PROFILE_KEYS,
    PROFILE_STORAGE_KEYS,
    SETTINGS_INVENTORY,
    WxSettingsModel,
    build_model_from_storage,
    persist_model_snapshot,
)

pytestmark = pytest.mark.unit


@pytest.fixture
def isolated_config(tmp_path, monkeypatch):
    config_path = tmp_path / "config.json"
    monkeypatch.setattr(
        "hpc_gui.config._storage_core._config_path", lambda: config_path
    )
    return config_path


def test_registry_mirrors_x11_enabled():
    assert "x11_trusted" in PROFILE_KEYS
    assert "x11_share_clipboard" in GLOBAL_KEYS
    assert PROFILE_STORAGE_KEYS["x11_trusted"] == "x11_trusted"
    assert "x11_trusted" in LIVE_APPLY_KEYS
    # Clipboard sharing applies on the next server start, never live.
    assert "x11_share_clipboard" not in LIVE_APPLY_KEYS
    by_key = {row["key"]: row for row in SETTINGS_INVENTORY}
    for key in ("x11_enabled", "x11_trusted", "x11_share_clipboard"):
        assert key in by_key
        row = by_key[key]
        for field in ("key", "owner", "type", "persisted", "consumer",
                      "ui_control", "scope"):
            assert row[field] not in (None, ""), (key, field)


def test_profile_round_trip_x11_trusted(isolated_config):
    from hpc_gui.config import storage as _storage

    _storage.upsert_profile(
        {"name": "p8-trusted", "x11_forwarding": True, "x11_trusted": True}
    )
    _storage.save_config(
        {**_storage.load_config(), "last_profile": "p8-trusted"}
    )
    snap = build_model_from_storage().snapshot()
    assert snap.profile_settings["x11_enabled"] is True
    assert snap.profile_settings["x11_trusted"] is True
    snap.profile_settings["x11_trusted"] = False
    persist_model_snapshot(snap)
    record = next(
        p for p in _storage.load_profiles() if p.get("name") == "p8-trusted"
    )
    assert record["x11_trusted"] is False
    assert record["x11_forwarding"] is True


def test_info_and_cli_carry_trusted():
    from hpc_gui.ssh.contracts import SSHConnInfo
    from hpc_gui.wx_connection_model import ssh_info_from_profile

    info = SSHConnInfo(host="h", port=22, x11_forwarding=True, x11_trusted=True)
    assert info.x11_trusted is True
    assert SSHConnInfo(host="h", port=22).x11_trusted is False
    model = SimpleNamespace(
        decide_host_key=lambda req: "reject",
        answer_keyboard_interactive=lambda req: [],
    )
    out = ssh_info_from_profile(
        {"host": "h", "x11_forwarding": True, "x11_trusted": True}, model
    )
    assert out.x11_trusted is True
    out2 = ssh_info_from_profile({"host": "h"}, model)
    assert out2.x11_trusted is False


def test_clipboard_setting_is_not_live_and_documents_next_start():
    assert "x11_share_clipboard" not in LIVE_APPLY_KEYS
    by_key = {row["key"]: row for row in SETTINGS_INVENTORY}
    row = by_key["x11_share_clipboard"]
    assert row["live"] is False
    assert "next server start" in row["consumer"]


def test_collect_profile_ands_trusted_with_x11():
    from hpc_gui.wx_connection_dialog_profile import (
        ConnectionDialogProfileMixin as Profile,
    )

    class _Ctrl:
        def __init__(self, value=False):
            self._value = value

        def GetValue(self):
            return self._value

        def GetSelection(self):
            return 0

    class _Dlg(Profile):
        pass

    def _dlg(x11: bool, trusted: bool) -> _Dlg:
        dlg = _Dlg()
        dlg.cb_x11 = _Ctrl(x11)
        dlg.cb_x11_trusted = _Ctrl(trusted)
        dlg.profile_name_ctrl = _Ctrl("")
        dlg.host_ctrl = _Ctrl("example.org")
        dlg.port_ctrl = _Ctrl("22")
        dlg.username_ctrl = _Ctrl("user01")
        dlg.project_ctrl = _Ctrl("")
        dlg.account_ctrl = _Ctrl("")
        dlg.password_ctrl = _Ctrl("")
        dlg.key_path_ctrl = _Ctrl("")
        dlg.cb_host_key_policy = _Ctrl(False)
        dlg.cb_cli_allowed = _Ctrl(False)
        dlg.sp_keepalive = _Ctrl(30)
        dlg.sp_transfer_parallelism = _Ctrl(1)
        dlg.sp_ssh_timeout = _Ctrl(0)
        dlg.cb_save_password = _Ctrl(False)
        dlg.rb_prompt_edit_only = _Ctrl(False)
        dlg._wx = SimpleNamespace(OK=1, ICON_WARNING=1)
        dlg._initial_profile = {}
        dlg._provider_template = None
        dlg._template_action_taken = False
        dlg._system_template_source = None
        dlg._system_form_values = lambda: {}
        dlg.cb_jump_enabled = _Ctrl(False)
        dlg.jump_host_ctrl = _Ctrl("")
        dlg.sp_jump_port = _Ctrl(22)
        dlg.jump_username_ctrl = _Ctrl("")
        dlg.jump_key_path_ctrl = _Ctrl("")
        dlg.cb_jump_host_key_policy = _Ctrl(False)
        dlg.default_local_dir_ctrl = _Ctrl("")
        return dlg

    assert _dlg(True, True)._collect_profile()["x11_trusted"] is True
    assert _dlg(True, False)._collect_profile()["x11_trusted"] is False
    # Disabled-but-checked trusted box must not enable trusted X11 alone.
    assert _dlg(False, True)._collect_profile()["x11_trusted"] is False
    assert _dlg(False, False)._collect_profile()["x11_trusted"] is False


def test_view_creates_trusted_checkbox_disabled():
    from pathlib import Path as _Path

    view_path = (
        _Path(__file__).resolve().parents[1]
        / "src"
        / "hpc_gui"
        / "wx_connection_dialog_view.py"
    )
    text = view_path.read_text(encoding="utf-8")
    anchor = text.index("self.cb_x11_trusted = ")
    window = text[anchor:anchor + 600]
    assert "cb_x11_trusted.Enable(False)" in window


def test_dialog_checkbox_enabled_only_with_x11():
    from hpc_gui.wx_connection_dialog_events import (
        ConnectionDialogEventsMixin as Events,
    )
    from hpc_gui.wx_connection_dialog_profile import (
        ConnectionDialogProfileMixin as Profile,
    )

    class _Ctrl:
        def __init__(self, value=False):
            self._value = value
            self.enabled = None

        def GetValue(self):
            return self._value

        def SetValue(self, value):
            self._value = bool(value)

        def Enable(self, flag):
            self.enabled = bool(flag)

    class _Dlg(Profile, Events):
        pass

    dlg = _Dlg()
    dlg.cb_x11 = _Ctrl(True)
    dlg.cb_x11_trusted = _Ctrl(False)
    dlg._on_x11_toggle(True)
    assert dlg.cb_x11_trusted.enabled is True
    dlg.cb_x11_trusted.SetValue(True)
    dlg._on_x11_toggle(False)
    assert dlg.cb_x11_trusted.enabled is False
    # Turning X11 off clears trusted, so re-enabling never restores it silently.
    assert dlg.cb_x11_trusted.GetValue() is False
    dlg._on_x11_toggle(True)
    assert dlg.cb_x11_trusted.GetValue() is False

    dlg2 = _Dlg()
    dlg2.cb_x11 = _Ctrl(True)
    dlg2.cb_x11_trusted = _Ctrl(False)
    dlg2.profile_name_ctrl = _Ctrl("")
    dlg2.host_ctrl = _Ctrl("example.org")
    dlg2.port_ctrl = _Ctrl("22")
    dlg2.username_ctrl = _Ctrl("user01")
    dlg2.project_ctrl = _Ctrl("")
    dlg2.account_ctrl = _Ctrl("")
    dlg2.password_ctrl = _Ctrl("")
    dlg2.key_path_ctrl = _Ctrl("")
    dlg2.cb_host_key_policy = SimpleNamespace(GetSelection=lambda: 0)
    dlg2.cb_cli_allowed = _Ctrl(False)
    dlg2.sp_keepalive = SimpleNamespace(GetValue=lambda: 30)
    dlg2.sp_transfer_parallelism = SimpleNamespace(GetValue=lambda: 1)
    dlg2.sp_ssh_timeout = SimpleNamespace(GetValue=lambda: 0)
    dlg2.cb_save_password = _Ctrl(False)
    dlg2.rb_prompt_edit_only = _Ctrl(False)
    dlg2._wx = SimpleNamespace(OK=1, ICON_WARNING=1)
    dlg2._initial_profile = {}
    dlg2._provider_template = None
    dlg2._template_action_taken = False
    dlg2._system_template_source = None
    dlg2._system_form_values = lambda: {}
    dlg2.cb_jump_enabled = _Ctrl(False)
    dlg2.jump_host_ctrl = _Ctrl("")
    dlg2.sp_jump_port = SimpleNamespace(GetValue=lambda: 22)
    dlg2.jump_username_ctrl = _Ctrl("")
    dlg2.jump_key_path_ctrl = _Ctrl("")
    dlg2.cb_jump_host_key_policy = SimpleNamespace(GetSelection=lambda: 0)
    dlg2.default_local_dir_ctrl = _Ctrl("")
    profile = dlg2._collect_profile()
    assert profile is not None
    assert profile["x11_forwarding"] is True
    assert profile["x11_trusted"] is False


def test_wx_settings_model_accepts_new_keys():
    model = WxSettingsModel()
    model.set_profile("x11_trusted", True)
    model.set_global("x11_share_clipboard", False)
    snap = model.snapshot()
    assert snap.profile_settings["x11_trusted"] is True
    assert snap.global_settings["x11_share_clipboard"] is False
