"""Update dialog buttons must not assert when the dialog is not modal."""

from hpc_gui._wx_updater_lifecycle import _UpdateDialogLifecycleMixin


class _FakeDialog:
    def __init__(self, modal):
        self.modal = modal
        self.calls = []

    def IsModal(self):
        return self.modal

    def EndModal(self, code):
        if not self.modal:
            raise AssertionError("EndModal() called for non modal dialog")
        self.calls.append(("EndModal", code))

    def Hide(self):
        self.calls.append(("Hide",))


class _View(_UpdateDialogLifecycleMixin):
    def __init__(self, dlg):
        self.dlg = dlg


def test_finish_ends_a_modal_dialog_with_the_code():
    dlg = _FakeDialog(modal=True)
    _View(dlg)._finish(5100)
    assert dlg.calls == [("EndModal", 5100)]


def test_finish_hides_a_modeless_dialog_instead_of_asserting():
    dlg = _FakeDialog(modal=False)
    _View(dlg)._finish(5100)
    assert dlg.calls == [("Hide",)]


def test_view_buttons_use_the_modal_safe_finish():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "src" / "hpc_gui"
    for name in ("_wx_updater_available_views.py", "_wx_updater_progress_views.py"):
        text = (root / name).read_text(encoding="utf-8")
        assert "self.dlg.EndModal(" not in text, name
