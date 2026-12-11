"""Every control on the connection-profile dialog does what it says.

Drives the buttons, inputs and checkboxes through real wx events, saves through
the production profile service into isolated storage, reloads the profile into
an edit dialog and checks that each value reaches the SSH connection request.
No dialog is shown modally and no network connection is made.
"""

import json
import tempfile
from pathlib import Path

import pytest

wx = pytest.importorskip("wx")

SCHEDULER = {
    "squeue_ctrl": "squeue -u probeuser",
    "sbatch_ctrl": "sbatch --parsable",
    "scancel_ctrl": "scancel",
    "sacct_ctrl": "sacct -X",
    "scontrol_ctrl": "scontrol show job",
    "status_cmd_ctrl": "sinfo -s",
    "active_job_ids_ctrl": "squeue -h -o %i",
    "job_state_ctrl": "squeue -h -o %T -j {job_id}",
}


@pytest.fixture()
def storage(monkeypatch):
    tmp = tempfile.TemporaryDirectory()
    monkeypatch.setattr(Path, "home", lambda: Path(tmp.name))
    import hpc_gui.config.storage as cfg_storage
    import hpc_gui.core.paths as paths_mod
    import hpc_gui.plugins.storage as plug_storage

    fake = Path(tmp.name) / ".truba_slurm_gui"
    fake.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(paths_mod, "app_data_dir", lambda: fake)
    monkeypatch.setattr(cfg_storage, "app_data_dir", lambda: fake)
    monkeypatch.setattr(plug_storage, "app_data_dir", lambda: fake)
    monkeypatch.setattr(plug_storage, "plugins_root", lambda override=None: fake / "plugins")
    cfg_storage.save_config({"profiles": [], "settings": {}})
    yield fake
    tmp.cleanup()


@pytest.fixture()
def env(wx_app, storage, monkeypatch, tmp_path):
    """A parent frame, captured message boxes and stubbed file pickers."""
    frame = wx.Frame(None)
    boxes = []
    monkeypatch.setattr(wx, "MessageBox", lambda msg, *a, **k: boxes.append(str(msg)) or wx.OK)
    paths = {"key": tmp_path / "id_test", "jump": tmp_path / "id_jump", "local": tmp_path / "localstart"}
    paths["key"].write_text("x")
    paths["jump"].write_text("x")
    paths["local"].mkdir()
    picks = []

    class FakeFileDialog:
        def __init__(self, *a, **k):
            pass

        def ShowModal(self):
            return wx.ID_OK

        def GetPath(self):
            return picks.pop(0)

        def Destroy(self):
            pass

    class FakeDirDialog(FakeFileDialog):
        def GetPath(self):
            return str(paths["local"])

    monkeypatch.setattr(wx, "FileDialog", FakeFileDialog)
    monkeypatch.setattr(wx, "DirDialog", FakeDirDialog)
    yield {"frame": frame, "boxes": boxes, "paths": paths, "picks": picks}
    frame.Destroy()


def _fire(ctrl, evt_type, value=None):
    evt = wx.CommandEvent(evt_type, ctrl.GetId())
    evt.SetEventObject(ctrl)
    if value is not None:
        evt.SetInt(int(value))
    ctrl.GetEventHandler().ProcessEvent(evt)


def _click(button):
    _fire(button, wx.wxEVT_BUTTON)


def _tick(checkbox, value):
    checkbox.SetValue(value)
    _fire(checkbox, wx.wxEVT_CHECKBOX, value)


def _dialog(frame, **kwargs):
    from hpc_gui.wx_connection_dialog import WxConnectionDialog

    dialog = WxConnectionDialog(frame, **kwargs)
    dialog.ended = []
    dialog.dlg.EndModal = dialog.ended.append
    return dialog


def _button_beside(dialog, ctrl):
    def walk(window):
        for child in window.GetChildren():
            if isinstance(child, wx.Button) and child.GetContainingSizer() is ctrl.GetContainingSizer():
                yield child
            yield from walk(child)

    found = list(walk(dialog.dlg))
    assert len(found) == 1, found
    return found[0]


def _fill(dialog, paths):
    dialog.profile_name_ctrl.SetValue("Probe profile")
    dialog.host_ctrl.SetValue("login.example.test")
    dialog.port_ctrl.SetValue("2222")
    dialog.username_ctrl.SetValue("probeuser")
    dialog.project_ctrl.SetValue("proj42")
    dialog.account_ctrl.SetValue("acct42")
    dialog.password_ctrl.SetValue("typed-not-saved")
    dialog.key_path_ctrl.SetValue(str(paths["key"]))
    dialog.system_name_ctrl.SetValue("ProbeHPC")
    dialog.home_dir_ctrl.SetValue("/home/probeuser")
    dialog.scratch_dir_ctrl.SetValue("/scratch/probeuser")
    for attr, value in SCHEDULER.items():
        getattr(dialog, attr).SetValue(value)
    dialog.cb_host_key_policy.SetSelection(1)
    dialog.sp_keepalive.SetValue(45)
    dialog.sp_ssh_timeout.SetValue(12.5)
    _tick(dialog.cb_jump_enabled, True)
    dialog.jump_host_ctrl.SetValue("jump.example.test")
    dialog.sp_jump_port.SetValue(2200)
    dialog.jump_username_ctrl.SetValue("jumpuser")
    dialog.jump_key_path_ctrl.SetValue(str(paths["jump"]))
    dialog.cb_jump_host_key_policy.SetSelection(1)
    dialog.sp_transfer_parallelism.SetValue(4)
    dialog.default_local_dir_ctrl.SetValue(str(paths["local"]))
    _tick(dialog.cb_x11, True)
    _tick(dialog.cb_cli_allowed, True)
    _tick(dialog.cb_save_password, False)


def _stored(name="Probe profile"):
    from hpc_gui.config.storage import load_profiles

    return next(p for p in load_profiles() if p.get("name") == name)


def test_toggles_checkboxes_and_browse_buttons_act(env):
    d = _dialog(env["frame"])
    _fire(d.cluster_toggle, wx.wxEVT_TOGGLEBUTTON, 1)
    assert d.cluster_panel.IsShown()
    _fire(d.cluster_toggle, wx.wxEVT_TOGGLEBUTTON, 0)
    assert not d.cluster_panel.IsShown()
    _fire(d.advanced_toggle, wx.wxEVT_TOGGLEBUTTON, 1)
    assert d.advanced_panel.IsShown()

    jump_children = (d.jump_host_ctrl, d.sp_jump_port, d.jump_username_ctrl, d.jump_key_path_ctrl,
                     d.btn_jump_browse, d.cb_jump_host_key_policy)
    _tick(d.cb_jump_enabled, False)
    assert not any(c.IsEnabled() for c in jump_children)
    _tick(d.cb_jump_enabled, True)
    assert all(c.IsEnabled() for c in jump_children)
    _tick(d.cb_save_password, False)
    assert not d.rb_prompt_when_needed.IsEnabled() and not d.rb_prompt_edit_only.IsEnabled()
    _tick(d.cb_save_password, True)
    assert d.rb_prompt_when_needed.IsEnabled() and d.rb_prompt_edit_only.IsEnabled()

    env["picks"][:] = [str(env["paths"]["key"]), str(env["paths"]["jump"])]
    _click(_button_beside(d, d.key_path_ctrl))
    assert d.key_path_ctrl.GetValue() == str(env["paths"]["key"])
    _click(d.btn_jump_browse)
    assert d.jump_key_path_ctrl.GetValue() == str(env["paths"]["jump"])
    _click(_button_beside(d, d.default_local_dir_ctrl))
    assert d.default_local_dir_ctrl.GetValue() == str(env["paths"]["local"])


@pytest.mark.parametrize(
    "field, value",
    [("host_ctrl", ""), ("port_ctrl", "abc"), ("port_ctrl", "70000"), ("jump_host_ctrl", "")],
)
def test_invalid_input_is_refused_with_a_message(env, field, value):
    saved = []
    d = _dialog(env["frame"], on_save=lambda p: saved.append(p) or True)
    _fill(d, env["paths"])
    getattr(d, field).SetValue(value)
    _click(d.btn_save)
    assert not saved and not d.ended
    assert len(env["boxes"]) == 1


def test_storage_and_template_buttons_act(env, monkeypatch):
    d = _dialog(env["frame"])
    area = {"id": "work", "label": "Work", "kind": "custom", "path_template": "/arf/work/{user}", "enabled": True}
    monkeypatch.setattr(d, "_open_storage_area_editor",
                        lambda existing=None: dict(area) if existing is None else {**existing, "label": "Work2"})
    _click(d.btn_storage_add)
    assert d.storage_list.GetCount() == 1
    d.storage_list.SetSelection(0)
    _click(d.btn_storage_edit)
    assert [row["label"] for row in d.storage_rows] == ["Work2"]
    _click(d.btn_storage_add)
    assert d.storage_list.GetCount() == 2
    d.storage_list.SetSelection(1)
    _click(d.btn_storage_remove)
    assert d.storage_list.GetCount() == 1

    menus = []

    def fake_popup(self, menu, *a, **k):
        labels = []
        for item in menu.GetMenuItems():
            sub = item.GetSubMenu()
            if sub is not None:
                labels.extend(i.GetItemLabelText() for i in sub.GetMenuItems() if not i.GetSubMenu())
        menus.append(labels)
        return True

    monkeypatch.setattr(wx.Window, "PopupMenu", fake_popup)
    _click(d.btn_system_templates)
    assert menus and menus[0]

    class FakeTextEntry:
        def __init__(self, *a, **k):
            pass

        def ShowModal(self):
            return wx.ID_OK

        def GetValue(self):
            return "Probe template"

        def Destroy(self):
            pass

    monkeypatch.setattr(wx, "TextEntryDialog", FakeTextEntry)
    _click(d.btn_save_system_template)
    from hpc_gui.config.system_profile import load_user_system_templates

    assert any(t.get("name") == "Probe template" for t in load_user_system_templates())


def test_every_field_round_trips_and_reaches_the_ssh_request(env):
    from hpc_gui.config.system_profile import profile_remote_directories
    from hpc_gui.services.connection_profile_service import save_profile
    from hpc_gui.wx_connection_model import ssh_info_from_profile

    saved = []
    d = _dialog(env["frame"], on_save=lambda p: saved.append(p) or True)
    _fill(d, env["paths"])
    _click(d.btn_save)
    assert saved and d.ended == [wx.ID_OK], env["boxes"]
    save_profile(saved[-1], plain_password=saved[-1]["password"], save_password=False)
    stored = _stored()
    assert "typed-not-saved" not in json.dumps(stored)

    e = _dialog(env["frame"], mode="edit", initial_profile=stored)
    paths = env["paths"]
    expected = {
        "profile_name_ctrl": "Probe profile", "host_ctrl": "login.example.test", "port_ctrl": "2222",
        "username_ctrl": "probeuser", "project_ctrl": "proj42", "account_ctrl": "acct42",
        "key_path_ctrl": str(paths["key"]), "system_name_ctrl": "ProbeHPC", "home_dir_ctrl": "/home/probeuser",
        "scratch_dir_ctrl": "/scratch/probeuser", "jump_host_ctrl": "jump.example.test",
        "jump_username_ctrl": "jumpuser", "jump_key_path_ctrl": str(paths["jump"]),
        "default_local_dir_ctrl": str(paths["local"]), **SCHEDULER,
    }
    assert {attr: getattr(e, attr).GetValue() for attr in expected} == expected
    assert (e.sp_keepalive.GetValue(), e.sp_jump_port.GetValue(), e.sp_transfer_parallelism.GetValue()) == (45, 2200, 4)
    assert e.sp_ssh_timeout.GetValue() == pytest.approx(12.5)
    assert (e.cb_x11.GetValue(), e.cb_cli_allowed.GetValue(), e.cb_jump_enabled.GetValue(),
            e.cb_save_password.GetValue()) == (True, True, True, False)
    assert (e.cb_host_key_policy.GetSelection(), e.cb_jump_host_key_policy.GetSelection()) == (1, 1)

    class Model:
        def decide_host_key(self, request):
            return "reject"

        def answer_keyboard_interactive(self, request):
            return []

    info = ssh_info_from_profile({**stored, "password": "typed"}, Model())
    assert (info.host, info.port, info.username, info.key_path) == (
        "login.example.test", 2222, "probeuser", str(paths["key"]))
    assert (info.host_key_policy, info.x11_forwarding, info.timeout, info.keepalive_interval_seconds) == (
        "strict", True, 12.5, 45)
    assert (info.jump.host, info.jump.port, info.jump.username, info.jump.host_key_policy,
            info.jump.keepalive_interval_seconds) == ("jump.example.test", 2200, "jumpuser", "strict", 45)
    assert profile_remote_directories(stored) == {"scratch_dir": "/scratch/probeuser", "home_dir": "/home/probeuser"}

    connected = []
    f = _dialog(env["frame"], mode="edit", initial_profile=stored, on_save=lambda p: True,
                on_save_and_connect=lambda p: connected.append(p) or True)
    _click(f.btn_save_connect)
    assert connected and f.ended == [wx.ID_OK]
    g = _dialog(env["frame"], mode="edit", initial_profile=stored)
    _click(g.btn_cancel)
    assert g.ended == [wx.ID_CANCEL]


def test_save_password_choices_store_the_secret_protected(env):
    from hpc_gui.services.connection_profile_service import decrypt_profile_password, save_profile

    saved = []
    d = _dialog(env["frame"], on_save=lambda p: saved.append(p) or True)
    _fill(d, env["paths"])
    _tick(d.cb_save_password, True)
    d.password_ctrl.SetValue("secret-pw-1")
    d.rb_prompt_when_needed.SetValue(True)
    _click(d.btn_save)
    collected = saved[-1]
    assert (collected["save_password"], collected["password_prompt_policy"]) == (True, "when-needed")
    save_profile(collected, plain_password="secret-pw-1", save_password=True, prompt_policy="when-needed",
                 ask_master=lambda confirm: "Master-test-1")
    stored = _stored()
    assert "secret-pw-1" not in json.dumps(stored)
    assert any(stored.get(k) for k in ("password_enc", "password_keychain_ref", "password_dpapi"))
    assert decrypt_profile_password(stored, allow_prompt=True,
                                    ask_master=lambda confirm: "Master-test-1") == "secret-pw-1"

    e = _dialog(env["frame"], mode="edit", initial_profile=stored, on_save=lambda p: saved.append(p) or True)
    if not e.rb_prompt_edit_only.IsShown():
        return  # "Do not ask" needs an account-bound secret store on this platform.
    _tick(e.cb_save_password, True)
    e.rb_prompt_edit_only.SetValue(True)
    e.password_ctrl.SetValue("secret-pw-2")
    _click(e.btn_save)
    assert saved[-1]["password_prompt_policy"] == "edit-only"
    save_profile(saved[-1], initial_profile=stored, plain_password="secret-pw-2", save_password=True,
                 prompt_policy="edit-only", original_name_override="Probe profile")
    protected = _stored()
    assert protected.get("password_dpapi") or protected.get("password_keychain_ref")
    assert "secret-pw-2" not in json.dumps(protected)
    assert _dialog(env["frame"], mode="edit", initial_profile=protected).rb_prompt_edit_only.GetValue() is True
