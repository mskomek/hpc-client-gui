"""Port validation names the actual problem: not numeric vs. out of range."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from hpc_gui.core.i18n import t
from hpc_gui.wx_connection_dialog_profile import ConnectionDialogProfileMixin


class _Ctrl:
    def __init__(self, value: str = "") -> None:
        self.value = value
        self.focused = False

    def GetValue(self) -> str:
        return self.value

    def SetFocus(self) -> None:
        self.focused = True


def _dialog(port: str):
    messages = []
    dialog = ConnectionDialogProfileMixin()
    dialog._wx = SimpleNamespace(
        MessageBox=lambda message, *args, **kwargs: messages.append(message),
        OK=1, ICON_WARNING=2,
    )
    dialog.port_ctrl = _Ctrl(port)
    dialog.host_ctrl = _Ctrl("")
    return dialog, messages


@pytest.mark.parametrize("port", ["0", "65536", "-1", "99999"])
def test_out_of_range_port_reports_range_not_numeric(port):
    dialog, messages = _dialog(port)

    assert dialog._collect_profile() is None
    assert messages == [t("login.err_port_range")]
    assert t("login.err_port_range") != t("login.err_port_numeric")
    assert dialog.port_ctrl.focused


def test_non_numeric_port_reports_numeric():
    dialog, messages = _dialog("ssh")

    assert dialog._collect_profile() is None
    assert messages == [t("login.err_port_numeric")]
