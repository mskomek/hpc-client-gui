"""A missing job work directory is reported inline, never as a modal dialog."""

from __future__ import annotations

from types import SimpleNamespace

from hpc_gui.jobs.files_controller import JobFilesBindings, JobFilesController


class _Label:
    def __init__(self) -> None:
        self.text = ""

    def SetLabel(self, text: str) -> None:
        self.text = text


class _Widget:
    def Show(self) -> None:
        pass

    def Hide(self) -> None:
        pass

    def Layout(self) -> None:
        pass


def _bindings(navigate, load=lambda **kwargs: None):
    modals = []
    resets = []
    context = SimpleNamespace(job_id="12345", name="mockjob", workdir="/work/mockjob")
    browser = _Widget()
    browser._wx_remote_controls = {"navigate": navigate, "load": load}
    browser._wx_remote_reset = lambda: resets.append(True)
    fake_wx = SimpleNamespace(
        MessageBox=lambda *args, **kwargs: modals.append(args), OK=1, ICON_ERROR=2, ICON_INFORMATION=4,
    )
    bindings = JobFilesBindings(
        wx=fake_wx,
        model=SimpleNamespace(selected_job_store=SimpleNamespace(context=context)),
        state={},
        browser=browser,
        directory_model=None,
        no_selection_panel=_Widget(),
        header=_Widget(),
        browser_sizer=_Widget(),
        job_header=_Label(),
        workdir_label=_Label(),
        open_main_files=None,
    )
    return bindings, modals, resets


def test_missing_workdir_on_selection_is_inline_not_modal(monkeypatch):
    import hpc_gui.jobs.files_controller as controller_module

    monkeypatch.setattr(
        controller_module, "resolve_job_directory",
        lambda context: SimpleNamespace(path="/work/mockjob", verified=True, source="workdir"),
    )

    def navigate(path):
        raise FileNotFoundError(2, "No such file", path)

    bindings, modals, resets = _bindings(navigate)
    JobFilesController(bindings).navigate_to_workdir()

    assert modals == []
    assert resets == [True]
    assert "/work/mockjob" in bindings.workdir_label.text
    assert "No such file" in bindings.workdir_label.text


def test_missing_workdir_reported_by_async_load_is_inline_not_modal(monkeypatch):
    import hpc_gui.jobs.files_controller as controller_module

    monkeypatch.setattr(
        controller_module, "resolve_job_directory",
        lambda context: SimpleNamespace(path="/work/mockjob", verified=True, source="workdir"),
    )
    pending = []

    def load(*, on_error=None):
        # The real listing fails on a worker and reports back later.
        pending.append(on_error)

    bindings, modals, resets = _bindings(lambda path: None, load)
    JobFilesController(bindings).navigate_to_workdir()
    assert len(pending) == 1 and callable(pending[0])
    pending[0](FileNotFoundError(2, "No such file", "/work/mockjob"))

    assert modals == []
    assert resets == [True]
    assert "/work/mockjob" in bindings.workdir_label.text
    assert "No such file" in bindings.workdir_label.text
