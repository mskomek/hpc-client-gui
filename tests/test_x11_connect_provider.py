"""Connect wiring: provider is set only for X11 profiles on Windows."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import hpc_gui.wx_connection_model as wx_model
from hpc_gui import x11_session_support as support
from hpc_gui.ssh.x11_forwarding import X11Status


class _FakeX11:
    def __init__(self) -> None:
        self.provider = None
        self.calls: list[str] = []
        self.status = X11Status("off", "")

    def set_target_provider(self, provider) -> None:
        self.calls.append("set_target_provider")
        self.provider = provider


class _FakeSSH:
    def __init__(self, *args, **kwargs) -> None:
        self.x11 = _FakeX11()
        self.connect_calls = 0
        self.order: list[str] = []
        self._wx_output_subscribers: list = []
        # Wrap set_target_provider to record ordering vs connect().
        original = self.x11.set_target_provider

        def recording(provider):
            self.order.append("provider")
            return original(provider)

        self.x11.set_target_provider = recording  # type: ignore[method-assign]

    def connect(self) -> None:
        self.connect_calls += 1
        self.order.append("connect")

    def close(self) -> None:
        pass


class _FakeModel:
    def decide_host_key(self, request):
        return "reject"

    def answer_keyboard_interactive(self, request):
        return []


def _patch_backends(monkeypatch):
    monkeypatch.setattr(
        wx_model, "SSHFilesBackend", lambda ssh: object(), raising=False
    )
    monkeypatch.setattr(
        wx_model, "SSHSlurmBackend", lambda ssh, system: object(), raising=False
    )


def test_configure_sets_provider_only_for_x11_on_windows(monkeypatch):
    monkeypatch.setattr(os, "name", "nt")
    marker = object()
    monkeypatch.setattr(
        "hpc_gui.services.embedded_xserver.windows_target_provider",
        marker,
        raising=False,
    )
    import importlib

    import hpc_gui.services.embedded_xserver as embedded

    monkeypatch.setattr(embedded, "windows_target_provider", marker, raising=False)
    ssh = _FakeSSH()
    support.configure_x11_provider_for_profile({"x11_forwarding": True}, ssh)
    assert ssh.x11.provider is marker

    ssh2 = _FakeSSH()
    support.configure_x11_provider_for_profile({"x11_forwarding": False}, ssh2)
    assert ssh2.x11.provider is None

    monkeypatch.setattr(os, "name", "posix")
    ssh3 = _FakeSSH()
    support.configure_x11_provider_for_profile({"x11_forwarding": True}, ssh3)
    assert ssh3.x11.provider is None


def test_connect_profile_wires_provider_before_connect(monkeypatch):
    monkeypatch.setattr(os, "name", "nt")
    sentinel = object()
    import hpc_gui.services.embedded_xserver as embedded

    monkeypatch.setattr(embedded, "windows_target_provider", sentinel, raising=False)
    created: dict[str, _FakeSSH] = {}

    def _factory(*args, **kwargs):
        ssh = _FakeSSH()
        created["ssh"] = ssh
        return ssh

    monkeypatch.setattr(wx_model, "SSHClientWrapper", _factory)
    _patch_backends(monkeypatch)
    profile = {
        "name": "fixture",
        "host": "example.org",
        "port": 22,
        "username": "user01",
        "x11_forwarding": True,
    }
    session = wx_model.connect_profile(profile, _FakeModel())
    ssh = created["ssh"]
    assert ssh.x11.provider is sentinel
    assert ssh.order == ["provider", "connect"]
    assert session["ssh"] is ssh


def test_connect_profile_leaves_provider_alone_when_x11_off(monkeypatch):
    monkeypatch.setattr(os, "name", "nt")
    created: dict[str, _FakeSSH] = {}

    def _factory(*args, **kwargs):
        ssh = _FakeSSH()
        created["ssh"] = ssh
        return ssh

    monkeypatch.setattr(wx_model, "SSHClientWrapper", _factory)
    _patch_backends(monkeypatch)
    profile = {
        "name": "fixture",
        "host": "example.org",
        "port": 22,
        "username": "user01",
        "x11_forwarding": False,
    }
    wx_model.connect_profile(profile, _FakeModel())
    assert created["ssh"].x11.provider is None
    assert created["ssh"].order == ["connect"]


def test_connect_profile_leaves_provider_alone_off_windows(monkeypatch):
    monkeypatch.setattr(os, "name", "posix")
    created: dict[str, _FakeSSH] = {}

    def _factory(*args, **kwargs):
        ssh = _FakeSSH()
        created["ssh"] = ssh
        return ssh

    monkeypatch.setattr(wx_model, "SSHClientWrapper", _factory)
    _patch_backends(monkeypatch)
    profile = {
        "name": "fixture",
        "host": "example.org",
        "port": 22,
        "username": "user01",
        "x11_forwarding": True,
    }
    wx_model.connect_profile(profile, _FakeModel())
    assert created["ssh"].x11.provider is None


def test_cli_info_helper_sets_provider_only_on_windows(monkeypatch):
    from hpc_gui.ssh.contracts import SSHConnInfo

    monkeypatch.setattr(os, "name", "nt")
    import hpc_gui.services.embedded_xserver as embedded

    sentinel = object()
    monkeypatch.setattr(embedded, "windows_target_provider", sentinel, raising=False)
    ssh = _FakeSSH()
    info = SSHConnInfo(host="example.org", port=22, username="user01", x11_forwarding=True)
    support.configure_x11_provider_for_info(info, ssh)
    assert ssh.x11.provider is sentinel

    monkeypatch.setattr(os, "name", "posix")
    ssh2 = _FakeSSH()
    support.configure_x11_provider_for_info(info, ssh2)
    assert ssh2.x11.provider is None
