"""FTP transfer cancellation tests with blocked in-process sockets only."""

from __future__ import annotations

import threading
from ftplib import FTP
from types import MethodType

import pytest

from hpc_gui.services.files_ftp import FTPFilesBackend
from hpc_gui.services.transfer_controller import TransferController, TransferItem


class _BlockedSocket:
    def __init__(self):
        self.closed = threading.Event()

    def shutdown(self, _how):
        self.closed.set()

    def close(self):
        self.closed.set()

    def sendall(self, _data):
        self.closed.wait()
        raise OSError("closed")

    def recv(self, _size):
        self.closed.wait()
        raise OSError("closed")


@pytest.mark.parametrize("operation", ["upload", "download"])
def test_blocked_ftp_retr_or_stor_closes_control_and_data_sockets(tmp_path, monkeypatch, operation):
    reached = threading.Event()
    control = _BlockedSocket()
    data = _BlockedSocket()
    ftp = FTPFilesBackend.__new__(FTPFilesBackend)
    # Use the production tracked adapter without connecting to a server.
    from hpc_gui.services.files_ftp import _TrackedFTP
    ftp.ftp = _TrackedFTP(encoding="utf-8")
    ftp.ftp.sock = control
    ftp.ftp.voidcmd = lambda _command: "200 OK"
    ftp.stat = MethodType(lambda self, _path: (0 if operation == "upload" else 1, 0), ftp)
    ftp._ensure_parent_dirs = MethodType(lambda self, _path: None, ftp)

    monkeypatch.setattr(FTP, "ntransfercmd", lambda self, _cmd, rest=None: (data, None))

    def blocked_upload(self, command, handle, callback=None):
        channel, _size = self.ntransfercmd(command)
        reached.set()
        channel.sendall(handle.read(1) or b"x")

    def blocked_download(self, command, callback, blocksize=8192, rest=None):
        channel, _size = self.ntransfercmd(command, rest)
        reached.set()
        channel.recv(1)

    ftp.ftp.storbinary = MethodType(blocked_upload, ftp.ftp)
    ftp.ftp.retrbinary = MethodType(blocked_download, ftp.ftp)
    source = tmp_path / "source.bin"
    source.write_bytes(b"payload")
    destination = tmp_path / "destination.bin"
    item = TransferItem(
        "upload" if operation == "upload" else "download",
        str(source) if operation == "upload" else "/remote/source.bin",
        "/remote/destination.bin" if operation == "upload" else str(destination),
    )

    def run_transfer(current, progress, *, transfer_context):
        method = ftp.upload if operation == "upload" else ftp.download
        method(current.src, current.dst, progress_cb=progress, transfer_context=transfer_context)

    controller = TransferController([item], run_transfer)
    controller.start()
    assert reached.wait(2), "FTP fake never entered RETR/STOR"
    controller.cancel_all()
    assert controller.wait(5), "FTP worker stayed blocked after socket close"
    assert item.state == "Cancelled"
    assert controller.failed == [(item, "cancelled")]
    assert control.closed.is_set()
    assert data.closed.is_set()

