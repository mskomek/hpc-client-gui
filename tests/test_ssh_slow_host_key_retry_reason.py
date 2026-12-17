"""A retry after a slow host-key answer is not logged as a credential failure (F5)."""

from __future__ import annotations

from types import SimpleNamespace

import paramiko

import hpc_gui.ssh.host_keys as host_keys
from hpc_gui.ssh.retry import retry_connection


class _Key:
    def get_name(self):
        return "ssh-ed25519"

    def get_fingerprint(self):
        return b"\x01\x02"


def _answer_after(monkeypatch, seconds):
    clock = {"now": 100.0}
    monkeypatch.setattr(host_keys.time, "monotonic", lambda: clock["now"])

    def decide(_info):
        clock["now"] += seconds
        return "once"

    policy = host_keys._KnownHostsPolicy(None, decide)
    policy.missing_host_key(SimpleNamespace(), "mock.example", _Key())
    return clock


def _retry_messages():
    messages = []
    calls = {"n": 0}

    def operation():
        calls["n"] += 1
        if calls["n"] == 1:
            raise paramiko.AuthenticationException("Authentication failed.")
        return "ok"

    assert retry_connection(
        operation, attempts=2, on_retry=messages.append, delay_seconds=0,
        describe=host_keys.host_key_retry_reason,
    ) == "ok"
    return messages


def test_retry_after_slow_host_key_prompt_names_the_prompt(monkeypatch):
    _answer_after(monkeypatch, 20)

    messages = _retry_messages()

    assert "host key prompt was open for 20 s" in messages[0]
    assert "not a credential failure" in messages[0]


def test_quick_answer_keeps_plain_exception_name(monkeypatch):
    _answer_after(monkeypatch, 1)

    assert _retry_messages()[0].endswith("(AuthenticationException)")


def test_stale_slow_answer_does_not_leak_into_a_later_connection(monkeypatch):
    clock = _answer_after(monkeypatch, 20)
    clock["now"] += 600

    assert _retry_messages()[0].endswith("(AuthenticationException)")
