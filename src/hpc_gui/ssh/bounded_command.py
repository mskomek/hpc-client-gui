"""Bounded SSH command capture for noninteractive quota reads.

Unlike the interactive command runner, this path never logs remote output,
drains both streams, enforces an aggregate byte limit and closes its channel.
"""
from __future__ import annotations

from math import isfinite
from threading import Event, Thread
from time import monotonic, sleep

import paramiko

from hpc_gui.ssh.text import decode_remote_text

MAX_CHANNEL_OPEN_SECONDS = 2.0


def run_bounded_ssh_command(
    client, command: str, timeout: float, max_output: int, cancel_event: Event | None = None
) -> str:
    """Return stdout for a successful command, or raise a sanitized error.

    The deadline includes opening the session and the exec request reply.
    Only the dedicated command channel is closed on failure.
    """
    if not isfinite(timeout) or timeout <= 0 or max_output < 1:
        raise ValueError("invalid quota transport limits")
    if client is None:
        raise RuntimeError("SSH client not connected")
    transport = client.get_transport()
    if transport is None or not transport.is_active() or not transport.is_authenticated():
        raise RuntimeError("SSH transport not connected")
    deadline = monotonic() + timeout

    def remaining() -> float:
        seconds = deadline - monotonic()
        if seconds <= 0:
            raise TimeoutError("quota command deadline")
        return seconds

    def check_cancelled() -> None:
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("quota command cancelled")

    check_cancelled()
    try:
        channel = transport.open_session(timeout=min(remaining(), MAX_CHANNEL_OPEN_SECONDS))
    except paramiko.SSHException as exc:
        if "timeout opening channel" in str(exc).casefold():
            raise TimeoutError("quota channel open deadline") from exc
        raise
    acknowledged = Event()
    request_errors = []
    request_thread = None

    def request_exec():
        try:
            channel.exec_command(command)
        except Exception as exc:
            request_errors.append(type(exc).__name__)
        finally:
            acknowledged.set()

    try:
        check_cancelled()
        # Paramiko's exec_command waits for a request reply without respecting
        # Channel.settimeout. Drain concurrently, even before the reply.
        request_thread = Thread(target=request_exec, name="quota-exec-request", daemon=True)
        request_thread.start()
        output = bytearray()
        received = 0
        while True:
            check_cancelled()
            remaining()
            for ready, recv, capture in (
                (channel.recv_ready, channel.recv, True),
                (channel.recv_stderr_ready, channel.recv_stderr, False),
            ):
                if ready():
                    data = recv(min(16384, max_output - received + 1))
                    received += len(data)
                    if received > max_output:
                        raise ValueError("quota response exceeds byte limit")
                    if capture:
                        output.extend(data)
            if acknowledged.is_set():
                if request_errors:
                    raise RuntimeError("quota command request failed")
                if (channel.closed or channel.eof_received) and not (
                    channel.recv_ready() or channel.recv_stderr_ready()
                ) and channel.exit_status_ready():
                    code = channel.recv_exit_status()
                    if code != 0:
                        raise RuntimeError("quota command failed")
                    return decode_remote_text(bytes(output))
            # Do not busy-spin or extend the absolute deadline on activity.
            sleep(min(0.01, remaining()))
    finally:
        try:
            channel.close()
        finally:
            if request_thread is not None:
                request_thread.join(timeout=0.5)
