"""Deterministic transfer abort and lifecycle logging regressions."""

from __future__ import annotations

import logging
import os
import threading

import pytest

from support.mock_ssh_server import MOCK_PASSWORD, MOCK_USERNAME, MockSSHServer, _StubSFTPHandle
from hpc_gui.services.files_ssh import SSHFilesBackend
from hpc_gui.services.transfer_abort import TransferContext
from hpc_gui.services.transfer_abort import TransferContext
from hpc_gui.services.transfer_controller import TransferController, TransferItem
from hpc_gui.ssh.client import SSHClientWrapper, SSHConnInfo


def test_cancel_before_registration_closes_one_late_handle_once():
    context = TransferContext("stable-item")

    class Handle:
        closes = 0

        def close(self):
            self.closes += 1

    handle = Handle()
    context.abort()
    context.abort()
    context.register_handle(handle)
    context.register_handle(handle)
    assert handle.closes == 1


def test_idle_pending_cancel_marks_items_terminal():
    events = []
    items = [
        TransferItem("download", "/remote/one", "one"),
        TransferItem("download", "/remote/two", "two"),
    ]
    controller = TransferController(items, lambda _item, _progress: None,
                                    on_queue=lambda event, item: events.append((event, item)))
    controller.cancel_all()
    assert not controller.pending
    assert controller.wait(0)
    assert [item.state for item, error in controller.failed] == ["Cancelled", "Cancelled"]
    assert [error for _item, error in controller.failed] == ["cancelled", "cancelled"]
    assert [event for event, _item in events] == ["failed", "failed"]


def test_repeated_late_registration_closes_duplicate_handle_once():
    context = TransferContext("stable-item")

    class Handle:
        closes = 0

        def close(self):
            self.closes += 1

    handle = Handle()
    context.abort()
    context.abort()
    context.register_handle(handle)
    context.register_handle(handle)
    assert handle.closes == 1


def test_repeated_batches_reclaim_completed_item_runners():
    controller = TransferController([], lambda _item, _progress: None)

    for batch_number in range(25):
        item = TransferItem("upload", f"source-{batch_number}", f"/target-{batch_number}")
        runner = lambda _item, _progress: None
        assert controller.enqueue([item], run_item=runner)
        assert controller.wait(2)
        assert not controller._item_runners


def test_retryable_failed_runner_is_kept_until_history_is_removed():
    item = TransferItem("upload", "source", "/target")
    controller = TransferController([], lambda _item, _progress: None)

    def fail(_item, _progress):
        raise OSError("temporary")

    assert controller.enqueue([item], run_item=fail)
    assert controller.wait(2)
    assert item.item_id in controller._item_runners
    assert controller.remove_failed_items([item]) == 1
    assert item.item_id not in controller._item_runners


def test_blocked_mock_sftp_read_cancels_item_and_keeps_browsing(tmp_path, monkeypatch):
    # Paramiko's read-ahead worker may report EOF after the expected channel close.
    monkeypatch.setattr(threading, "excepthook", lambda _args: None)
    source = tmp_path / "remote" / "payload.bin"
    source.parent.mkdir()
    source.write_bytes(os.urandom(256 * 1024))
    reached = threading.Event()
    release = threading.Event()
    original_read = _StubSFTPHandle.read

    def blocked_read(handle, offset, length):
        if offset >= 32768 and not reached.is_set():
            reached.set()
            release.wait(5)
        return original_read(handle, offset, length)

    monkeypatch.setattr(_StubSFTPHandle, "read", blocked_read)
    with MockSSHServer(tmp_path) as server:
        ssh = SSHClientWrapper()
        ssh.connect(SSHConnInfo(
            host="127.0.0.1", port=server.port, username=MOCK_USERNAME,
            password=MOCK_PASSWORD, host_key_policy="accept-new",
            known_hosts_path=str(tmp_path / "known_hosts"),
        ))
        try:
            files = SSHFilesBackend(ssh)
            list(files.iterdir_entries("/remote"))  # warm shared browsing channel
            opened_transfer_channels = []
            open_transfer_sftp = ssh.open_transfer_sftp

            def tracked_open(transfer_context=None):
                sftp = open_transfer_sftp(transfer_context=transfer_context)
                if transfer_context is not None:
                    opened_transfer_channels.append(sftp.get_channel())
                return sftp

            ssh.open_transfer_sftp = tracked_open
            item = TransferItem("download", "/remote/payload.bin", str(tmp_path / "local.bin"))

            def run_transfer(current, progress, *, transfer_context):
                files.download(current.src, current.dst, progress_cb=progress,
                               transfer_context=transfer_context)

            controller = TransferController([item], run_transfer)
            controller.start()
            assert reached.wait(5), "mock server never reached the blocked read"
            controller.cancel_all()
            assert controller.wait(5), "item did not reach a terminal state after channel close"
            assert item.state == "Cancelled"
            assert controller.failed == [(item, "cancelled")]
            assert opened_transfer_channels and opened_transfer_channels[0].closed
            assert list(files.iterdir_entries("/remote"))[0].name == "payload.bin"
        finally:
            release.set()
            ssh.close()


def test_transfer_lifecycle_logs_are_ordered_redacted_and_terminal_once(caplog):
    caplog.set_level(logging.INFO, logger="hpc_gui.transfer")
    item = TransferItem("upload", r"C:\private\do-not-log-token.txt", "/remote/password=secret")

    def run_transfer(current, progress, *, transfer_context):
        transfer_context.set_phase("transferring")
        progress(3, 3)

    controller = TransferController([item], run_transfer)
    controller.start()
    assert controller.wait(2)
    lines = [line for line in caplog.messages if f"item={item.item_id}" in line]
    events = [line.split("transfer.", 1)[1].split(" ", 1)[0] for line in lines]
    assert events == ["enqueued", "started", "phase", "phase", "terminal"]
    assert sum("transfer.terminal" in line for line in lines) == 1
    assert "state=Completed" in lines[-1]
    assert "error_class=none" in lines[-1]
    assert item.src not in "\n".join(lines)
    assert item.dst not in "\n".join(lines)


def test_cancel_lifecycle_logs_complete_only_after_worker_ends(caplog):
    caplog.set_level(logging.INFO, logger="hpc_gui.transfer")
    entered = threading.Event()
    release = threading.Event()
    closed = threading.Event()
    item = TransferItem("download", "credential-path-secret", "private-target-token")

    class Handle:
        def close(self):
            closed.set()

    def run_transfer(_item, _progress, *, transfer_context):
        transfer_context.set_phase("opening")
        transfer_context.register_handle(Handle())
        entered.set()
        release.wait()
        transfer_context.check_cancelled()

    controller = TransferController([item], run_transfer)
    controller.start()
    assert entered.wait(2)
    controller.cancel_all()
    assert closed.wait(2)
    assert not controller.wait(0)
    release.set()
    assert controller.wait(2)

    lines = [line for line in caplog.messages if f"item={item.item_id}" in line]
    events = [line.split("transfer.", 1)[1].split(" ", 1)[0] for line in lines]
    assert events == [
        "enqueued", "started", "phase", "phase", "cancel_requested",
        "cancel_completed", "terminal",
    ]
    assert lines[-1].count("transfer.terminal") == 1
    assert "state=Cancelled" in lines[-1]
    assert "error_class=none" in lines[-1]
    assert "credential-path-secret" not in "\n".join(lines)
    assert "private-target-token" not in "\n".join(lines)

