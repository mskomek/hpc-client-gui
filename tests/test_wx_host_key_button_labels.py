"""Host-key prompt buttons name what they do instead of Yes/No/Cancel (F27)."""

from __future__ import annotations

import pytest

from hpc_gui.core.i18n import t

pytestmark = [pytest.mark.gui, pytest.mark.wx]


@pytest.mark.parametrize("button, decision", [("yes", "save"), ("no", "once"), ("cancel", "reject")])
def test_host_key_buttons_are_labelled_and_map_to_decisions(monkeypatch, wx_app, button, decision):
    wx = pytest.importorskip("wx")
    from hpc_gui.services.connection_controller import HostKeyRequest
    from hpc_gui.wx_connection import show_connection

    labels = []
    result = {"yes": wx.ID_YES, "no": wx.ID_NO, "cancel": wx.ID_CANCEL}[button]

    class _Dialog:
        def __init__(self, *args, **kwargs):
            pass

        def SetYesNoCancelLabels(self, yes, no, cancel):
            labels.append((yes, no, cancel))
            return True

        def ShowModal(self):
            return result

        def Destroy(self):
            pass

    monkeypatch.setattr(wx, "MessageDialog", _Dialog)
    show_connection(profiles=[])
    frame = [w for w in wx.GetTopLevelWindows() if hasattr(w, "_wx_connection_model")][-1]
    try:
        request = HostKeyRequest(hostname="mock.example", fingerprint="SHA256:abc", key_type="ssh-ed25519")
        assert frame._wx_connection_model._host_key_decision(request) == decision
    finally:
        frame.Destroy()

    assert labels == [(
        t("connection.host_key_trust_save"), t("connection.host_key_trust_once"), t("common.cancel"),
    )]
