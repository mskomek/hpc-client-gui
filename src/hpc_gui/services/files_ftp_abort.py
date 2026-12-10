"""Item-owned FTP socket registration for the FTP files backend."""

from __future__ import annotations

from ftplib import FTP


class TrackedFTP(FTP):
    """Expose each private data socket to the current transfer context."""

    transfer_context = None
    data_socket = None

    def ntransfercmd(self, cmd, rest=None):
        connection, size = super().ntransfercmd(cmd, rest)
        self.data_socket = connection
        if self.transfer_context is not None:
            self.transfer_context.register_handle(connection)
        return connection, size


def register_transfer_context(ftp, transfer_context) -> None:
    if transfer_context is None:
        return
    ftp.transfer_context = transfer_context
    control = getattr(ftp, "sock", None)
    if control is not None:
        transfer_context.register_handle(control)


def release_transfer_context(ftp, transfer_context, *, release_control: bool = True) -> None:
    if transfer_context is None:
        return
    data_socket = getattr(ftp, "data_socket", None)
    if data_socket is not None:
        transfer_context.release_handle(data_socket)
    if release_control:
        control = getattr(ftp, "sock", None)
        if control is not None:
            transfer_context.release_handle(control)
    ftp.data_socket = None
    if release_control:
        ftp.transfer_context = None
