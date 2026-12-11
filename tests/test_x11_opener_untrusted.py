"""Opener trusted/untrusted routing (piece 8).

Untrusted mode derives a restricted cookie; trusted mode keeps the provider
cookie; generation failure yields ``untrusted_failed`` + plain shell, never
the trusted cookie.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from hpc_gui.ssh import x11_shell as shell_mod  # noqa: E402
from hpc_gui.ssh.x11_forwarding import X11Status  # noqa: E402
from hpc_gui.ssh.x11_target import X11Target  # noqa: E402

pytestmark = pytest.mark.unit

TRUSTED = bytes(range(1, 17))
DERIVED = bytes(range(17, 33))


class _FakeClient:
    def __init__(self):
        self.invoked = 0

    def invoke_shell(self, **kwargs):
        self.invoked += 1
        return SimpleNamespace(plain=True)

    def get_transport(self):
        return SimpleNamespace()


class _Wrapper:
    def __init__(self, trusted: bool):
        self.info = SimpleNamespace(x11_forwarding=True, x11_trusted=trusted)
        self.client = _FakeClient()
        self.log = lambda _m: None


def _provider():
    return X11Target(
        kind="tcp",
        host="127.0.0.1",
        port=6010,
        cookie=TRUSTED,
        display_name="127.0.0.1:10",
        xauth_exe="/bundle/xauth.exe",
        xauthority="/app/Xauthority.1",
    )


def _opener(monkeypatch):
    opener = shell_mod.X11ShellOpener()
    opener.set_target_provider(_provider)
    monkeypatch.setattr(
        shell_mod, "open_shell_with_x11",
        lambda transport, forwarder, **kw: (
            SimpleNamespace(x11=True),
            X11Status("ok", ""),
        ),
    )
    return opener


def test_untrusted_uses_derived_cookie(monkeypatch):
    opener = _opener(monkeypatch)
    seen = {}

    def fake_derive(display, xauth_exe="xauth", xauthority=None, **kw):
        seen["display"] = display
        seen["xauth_exe"] = xauth_exe
        seen["xauthority"] = xauthority
        return DERIVED

    monkeypatch.setattr(shell_mod, "derive_untrusted_cookie", fake_derive)
    channel = opener.invoke_shell(_Wrapper(trusted=False))
    assert channel.x11 is True
    assert opener.status.state == "ok_restricted"
    fwd_cookie = None
    try:
        target = opener._forwarder._target_provider()
        fwd_cookie = target.cookie
    except Exception:
        fwd_cookie = None
    assert fwd_cookie == DERIVED
    assert seen == {
        "display": "127.0.0.1:10",
        "xauth_exe": "/bundle/xauth.exe",
        "xauthority": "/app/Xauthority.1",
    }


def test_trusted_uses_provider_cookie(monkeypatch):
    opener = _opener(monkeypatch)

    def _boom(*a, **k):
        raise AssertionError("untrusted derivation must not run when trusted")

    monkeypatch.setattr(shell_mod, "derive_untrusted_cookie", _boom)
    opener.invoke_shell(_Wrapper(trusted=True))
    assert opener.status.state == "ok_trusted"
    assert opener._forwarder._target_provider().cookie == TRUSTED


def test_failure_gives_untrusted_failed_plain_shell(monkeypatch):
    opener = _opener(monkeypatch)
    monkeypatch.setattr(
        shell_mod, "derive_untrusted_cookie", lambda *a, **k: None
    )
    wrapper = _Wrapper(trusted=False)
    channel = opener.invoke_shell(wrapper)
    assert getattr(channel, "plain", False) is True
    assert wrapper.client.invoked == 1
    assert opener.status.state == "untrusted_failed"
    assert opener.status.reason
    assert opener._forwarder is None
    assert TRUSTED.hex() not in (opener.status.reason or "")


def test_replace_failure_gives_untrusted_failed(monkeypatch):
    from dataclasses import FrozenInstanceError

    opener = _opener(monkeypatch)
    monkeypatch.setattr(
        shell_mod, "derive_untrusted_cookie", lambda *a, **k: DERIVED
    )

    def _bad_replace(_target, **_changes):
        raise FrozenInstanceError("no replace")

    import dataclasses as _dc

    monkeypatch.setattr(_dc, "replace", _bad_replace)
    wrapper = _Wrapper(trusted=False)
    channel = opener.invoke_shell(wrapper)
    assert getattr(channel, "plain", False) is True
    assert opener.status.state == "untrusted_failed"
    assert opener._forwarder is None
    assert TRUSTED.hex() not in (opener.status.reason or "")
    assert DERIVED.hex() not in (opener.status.reason or "")


def test_restart_during_setup_gives_untrusted_failed(monkeypatch):
    opener = _opener(monkeypatch)
    monkeypatch.setattr(
        shell_mod, "derive_untrusted_cookie", lambda *a, **k: DERIVED
    )
    calls = {"count": 0}

    def _changing_provider():
        calls["count"] += 1
        if calls["count"] == 1:
            return _provider()
        changed = _provider()
        return changed.__class__(
            kind=changed.kind,
            host=changed.host,
            port=changed.port + 1,
            path=changed.path,
            cookie=changed.cookie,
            display_name=changed.display_name,
            xauth_exe=changed.xauth_exe,
            xauthority=changed.xauthority,
        )

    opener.set_target_provider(_changing_provider)
    wrapper = _Wrapper(trusted=False)
    channel = opener.invoke_shell(wrapper)
    assert getattr(channel, "plain", False) is True
    assert opener.status.state == "untrusted_failed"
    assert opener.status.reason == (
        "local X server restarted during restricted X11 setup"
    )
    assert opener._forwarder is None


def test_missing_target_on_recheck_gives_untrusted_failed(monkeypatch):
    opener = _opener(monkeypatch)
    monkeypatch.setattr(
        shell_mod, "derive_untrusted_cookie", lambda *a, **k: DERIVED
    )
    calls = {"count": 0}

    def _vanishing_provider():
        calls["count"] += 1
        if calls["count"] == 1:
            return _provider()
        return None

    opener.set_target_provider(_vanishing_provider)
    wrapper = _Wrapper(trusted=False)
    opener.invoke_shell(wrapper)
    assert opener.status.state == "untrusted_failed"
    assert opener.status.reason == (
        "local X server restarted during restricted X11 setup"
    )


def test_per_channel_provider_refuses_on_target_change(monkeypatch):
    opener = _opener(monkeypatch)
    monkeypatch.setattr(
        shell_mod, "derive_untrusted_cookie", lambda *a, **k: DERIVED
    )
    current = {"target": _provider()}
    opener.set_target_provider(lambda: current["target"])
    opener.invoke_shell(_Wrapper(trusted=False))
    assert opener.status.state == "ok_restricted"
    per_channel = opener._forwarder._target_provider
    # Fresh target still matches: derived cookie is returned, never trusted.
    fresh = per_channel()
    assert fresh is not None
    assert fresh.cookie == DERIVED
    assert fresh.cookie != TRUSTED
    # Host change: channel refused.
    changed = current["target"]
    current["target"] = changed.__class__(
        kind=changed.kind,
        host="10.9.9.9",
        port=changed.port,
        path=changed.path,
        cookie=TRUSTED,
        display_name=changed.display_name,
        xauth_exe=changed.xauth_exe,
        xauthority=changed.xauthority,
    )
    assert per_channel() is None
    # Xauthority change: channel refused, trusted cookie never leaks.
    changed2 = _provider()
    current["target"] = changed2.__class__(
        kind=changed2.kind,
        host=changed2.host,
        port=changed2.port,
        path=changed2.path,
        cookie=TRUSTED,
        display_name=changed2.display_name,
        xauth_exe=changed2.xauth_exe,
        xauthority="/other/Xauthority.9",
    )
    refused = per_channel()
    assert refused is None
