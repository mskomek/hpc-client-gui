"""A literal "&" in translated labels is shown, not eaten as a mnemonic (F23)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from hpc_gui.core.i18n import t
from hpc_gui.wx_connection_dialog_translation import ConnectionDialogTranslationMixin
from hpc_gui.wx_view_support import mnemonic_safe, notebook_page_label


def test_mnemonic_safe_escapes_ampersands():
    assert mnemonic_safe("Save & Connect") == "Save && Connect"
    assert mnemonic_safe("Plain") == "Plain"


@pytest.mark.parametrize("platform_name, expected", [("win32", "Jobs && Outputs"), ("linux", "Jobs & Outputs")])
def test_notebook_label_escapes_only_where_tabs_use_mnemonics(monkeypatch, platform_name, expected):
    monkeypatch.setattr("sys.platform", platform_name)
    assert notebook_page_label("Jobs & Outputs") == expected


class _Widget:
    def __init__(self, parent=None, label="", **kwargs):
        self.label = label

    def SetLabel(self, label):
        self.label = label

    def SetHint(self, text):
        self.hint = text


def test_connection_dialog_labels_escape_ampersand_on_build_and_refresh():
    dialog = ConnectionDialogTranslationMixin()
    dialog._translation_bindings = []
    dialog._translation_choices = []
    dialog._wrapped_translation_labels = set()
    dialog._wx = SimpleNamespace(NOT_FOUND=-1)
    dialog.quota_backend_choice = SimpleNamespace(GetCount=lambda: 0)
    dialog.storage_list = SimpleNamespace(GetSelection=lambda: -1, GetCount=lambda: 0)
    dialog._refresh_storage_list = lambda: None

    button = dialog._translated_label(_Widget, None, "connection.save_and_connect")
    hint = _Widget()
    dialog._translated_text(hint, "SetHint", "connection.save_and_connect")
    assert "&" in t("connection.save_and_connect")
    assert button.label == mnemonic_safe(t("connection.save_and_connect"))

    button.label = ""
    dialog._refresh_translated_controls()
    assert button.label == mnemonic_safe(t("connection.save_and_connect"))
    assert hint.hint == t("connection.save_and_connect")
