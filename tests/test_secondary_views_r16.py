"""Native secondary window localization and destruction regression tests."""
import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.gui
@pytest.mark.wx
@pytest.mark.subprocess
@pytest.mark.parametrize("surface", ["settings", "plugins", "editor", "help"])
@pytest.mark.parametrize("languages", [("en", "tr", "en"), ("tr", "en", "tr")])
def test_secondary_view_keeps_state_and_releases_listener(tmp_path, surface, languages):
    pytest.importorskip("wx")
    root = Path(__file__).resolve().parents[1]
    code = r"""
import sys
from pathlib import Path
import wx
from hpc_gui.core import i18n
from hpc_gui.wx_settings_view import show_settings
from hpc_gui.wx_plugins_view import show_plugins
from hpc_gui.wx_plugins import WxPluginManagerModel
from hpc_gui.wx_editor_view import show_editor
from hpc_gui.wx_help import show_help, WxHelpModel

surface, folder, start_language, *transitions = sys.argv[1:]
i18n.set_language(start_language)
app = wx.App(False)
app.SetExitOnFrameDelete(False)
parent = wx.Frame(None)
parent.Show()
before = set(i18n._LANGUAGE_LISTENERS)
destroyed = []
if surface == "settings":
    show_settings(parent, settings={})
    host = next(w for w in wx.GetTopLevelWindows() if hasattr(w, "_wx_settings_state"))
    controls = host._wx_settings_controls
    controls["parallelism"].SetValue(3)
    choice, values = host._wx_settings_preference_controls["ftp_transfer_type"]
    choice.SetSelection(values.index("ascii"))
    def children(window):
        for child in window.GetChildren():
            yield child
            yield from children(child)
    attempts = next(w for w in children(host) if isinstance(w, wx.StaticText)
                    and w.GetLabel() == i18n.t("settings.ssh_connection_attempts"))
elif surface == "plugins":
    model = WxPluginManagerModel(root=Path(folder) / "plugins")
    model.set_registry([{"id":"org.fixture.test", "name":"Fixture", "version":"1.0.0"}])
    show_plugins(parent, model)
    host = next(w for w in wx.GetTopLevelWindows() if hasattr(w, "_wx_plugins_state"))
    controls = host._wx_plugins_controls
    controls["search"].SetValue("Fixture")
    wx.Yield()
    listing = controls["listing"]
    assert listing.GetItemCount() == 1
    listing.Select(0)
elif surface == "editor":
    host = show_editor(parent, path="", content="original", is_local=True,
                       on_destroy=lambda owner: destroyed.append(owner))
    controls = host._wx_editor_controls
    controls["editor"].SetValue("unsaved fixture")
    controls["find_in"].SetValue("fixture")
else:
    show_help(parent)
    host = next(w for w in wx.GetTopLevelWindows() if hasattr(w, "_wx_help_controls"))
    controls = host._wx_help_controls
    controls["search"].SetValue("ssh")
    wx.Yield()
    assert controls["results"].GetCount() > 0

listeners = set(i18n._LANGUAGE_LISTENERS) - before
assert listeners
child = wx.Panel(host)
child.Destroy()
wx.Yield()
assert listeners <= i18n._LANGUAGE_LISTENERS
for language in transitions:
    i18n.set_language(language)
    wx.Yield()
    if surface == "settings":
        assert controls["parallelism"].GetValue() == 3
        assert values[choice.GetSelection()] == "ascii"
        assert attempts.GetLabel() == i18n.t("settings.ssh_connection_attempts"), "attempts caption"
    elif surface == "plugins":
        assert controls["search"].GetValue() == "Fixture"
        assert listing.GetFirstSelected() == 0, "selected plugin lost"
        assert listing.GetColumn(0).GetText() == i18n.t("plugins.action")
        assert listing.GetColumn(1).GetText() == i18n.t("common.details")
    elif surface == "editor":
        assert controls["editor"].GetValue() == "unsaved fixture"
        assert controls["find_in"].GetValue() == "fixture"
        assert controls["save"].GetLabel() == i18n.t("editor.save")
    else:
        expected = [f"{r.title} ({r.context})" for r in WxHelpModel().search_help("ssh")]
        assert list(controls["results"].GetStrings()) == expected, "stale help results"
        assert controls["search"].GetValue() == "ssh"

host.Destroy()
wx.CallLater(250, app.ExitMainLoop)
app.MainLoop()
assert not (listeners & i18n._LANGUAGE_LISTENERS), "listener leaked"
if surface != "help":
    assert getattr(host, "_wx_" + surface + "_state")["closed"]
if surface == "editor":
    assert destroyed == [host]
i18n.set_language("en")
wx.Yield()
parent.Destroy()
print("SECONDARY_VIEW_PASS", surface, flush=True)
"""
    env = dict(os.environ, HPC_GUI_CONFIG_ROOT=str(tmp_path / "config"), PYTHONUTF8="1")
    env["PYTHONPATH"] = os.pathsep.join([str(root / "src"), env.get("PYTHONPATH", "")])
    result = subprocess.run([sys.executable, "-u", "-X", "faulthandler", "-c", code,
                             surface, str(tmp_path), *languages], cwd=root, env=env,
                            capture_output=True, text=True, encoding="utf-8", timeout=40)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "SECONDARY_VIEW_PASS" in result.stdout
