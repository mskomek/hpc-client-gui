"""Downloaded files follow the user's umask instead of tempfile's 0600 (F28)."""

from __future__ import annotations

import os
import stat

from hpc_gui.services import transfer_mode
from hpc_gui.services.transfer_mode import download_with_mode


class _Files:
    def download(self, remote_path, local_path):
        with open(local_path, "wb") as handle:
            handle.write(b"line one\nline two\n")


def test_ascii_download_gets_umask_mode_not_0600(tmp_path, monkeypatch):
    monkeypatch.setattr(transfer_mode, "transfer_resume_store_for_backend", lambda files: None)
    destination = tmp_path / "notes.txt"

    download_with_mode(_Files(), "/home/u/notes.txt", str(destination), "ascii")

    assert destination.read_text(encoding="utf-8").splitlines() == ["line one", "line two"]
    if os.name == "posix":
        expected = 0o666 & ~transfer_mode._current_umask()
        assert stat.S_IMODE(destination.stat().st_mode) == expected
        assert expected != 0o600


def test_default_mode_is_derived_from_umask(tmp_path, monkeypatch):
    target = tmp_path / "file.bin"
    target.write_bytes(b"x")
    os.chmod(target, 0o600)
    monkeypatch.setattr(transfer_mode, "_current_umask", lambda: 0o027)

    transfer_mode._apply_default_file_mode(target)

    if os.name == "posix":
        assert stat.S_IMODE(target.stat().st_mode) == 0o640
