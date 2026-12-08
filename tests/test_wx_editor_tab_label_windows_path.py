"""Editor tabs show only the file name for local Windows paths."""

from types import SimpleNamespace

from hpc_gui._wx_editor_documents import tab_label


def test_local_windows_path_shows_file_name():
    doc = SimpleNamespace(path=r"C:\Users\home\work\job.sh", is_local=True, dirty=False)
    assert tab_label(doc, "untitled") == "job.sh"


def test_dirty_local_windows_path_keeps_marker():
    doc = SimpleNamespace(path=r"C:\Users\home\work\job.sh", is_local=True, dirty=True)
    assert tab_label(doc, "untitled") == "job.sh *"


def test_remote_posix_path_unchanged():
    doc = SimpleNamespace(path="/home/u/run.slurm", is_local=False, dirty=False)
    assert tab_label(doc, "untitled") == "run.slurm"
