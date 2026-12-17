"""COMSPEC shim that runs VcXsrv's xkbcomp call without a console window."""

from __future__ import annotations

import subprocess
from pathlib import Path

from hpc_gui.services import embedded_xserver_launch as exl
from hpc_gui.services import hidden_comspec as hc

XKB = '""C:\\VcX srv\\xkbcomp" -w 1 "-RC:\\VcX srv\\xkb" -xkm "C:\\T\\xkb_a1" "out.xkm""'


APP = "C:\\Program Files\\HPC /c tools\\hpc-client-gui.exe"


def test_command_after_c_unquoted_program_as_crt_system_builds_it():
    # system() does not quote the program; even " /c" inside the path is safe
    # because the shim strips its own known executable path exactly.
    assert hc.command_after_c(APP + " /c " + XKB, program=APP) == XKB


def test_command_after_c_quoted_program():
    line = '"C:\\Program Files\\HPC\\hpc-client-gui.exe" /C ' + XKB
    assert hc.command_after_c(line) == XKB


def test_command_after_c_rejects_lines_without_switch_or_command():
    assert hc.command_after_c('"C:\\app.exe" --wx') is None
    assert hc.command_after_c("C:\\app.exe", program="C:\\app.exe") is None
    assert hc.command_after_c('"C:\\app.exe') is None
    assert hc.command_after_c('"C:\\app.exe" /c', program="x") is None
    assert hc.command_after_c('"C:\\app.exe" /c   ', program="x") is None
    assert hc.command_after_c('"C:\\app.exe" /cx dir', program="x") is None


def test_only_xkbcomp_calls_are_allowed():
    assert hc.is_xkbcomp_command(XKB)
    assert hc.is_xkbcomp_command('"C:\\v\\xkbcomp.exe" -w 1 -xkm "a" "b.xkm"')
    assert not hc.is_xkbcomp_command("dir")
    assert not hc.is_xkbcomp_command('"C:\\v\\xkbcomp" -w 1')
    assert not hc.is_xkbcomp_command('"C:\\evil.exe" -xkm "a" & xkbcomp')


def test_is_shim_invocation_needs_frozen_env_flag_and_switch():
    env = {hc.SHIM_ENV: "1"}
    assert hc.is_shim_invocation(["app.exe", "/c", "x"], env, frozen=True)
    assert hc.is_shim_invocation(["app.exe", "/C", "x"], env, frozen=True)
    assert not hc.is_shim_invocation(["app.exe", "/c", "x"], env, frozen=False)
    assert not hc.is_shim_invocation(["app.exe", "/c", "x"], {}, frozen=True)
    assert not hc.is_shim_invocation(["app.exe", "--wx"], env, frozen=True)
    assert not hc.is_shim_invocation(["app.exe"], env, frozen=True)


SPACED = "D:\\Apps\\New folder (2) - Copy\\hpc-client-gui.exe"


def test_is_shim_invocation_with_unquoted_path_containing_spaces(monkeypatch):
    # system() does not quote COMSPEC, so the C runtime splits our own path:
    # argv[1] is "folder", not "/c". The raw command line must still match,
    # or every xkbcomp call would open another GUI window (relaunch loop).
    monkeypatch.setattr(hc.sys, "executable", SPACED)
    env = {hc.SHIM_ENV: "1"}
    argv = ["D:\\Apps\\New", "folder", "(2)", "-", "Copy\\hpc-client-gui.exe", "/c", XKB]
    raw = SPACED + " /c " + XKB
    assert hc.is_shim_invocation(argv, env, frozen=True, command_line=raw)
    assert not hc.is_shim_invocation(argv, env, frozen=False, command_line=raw)
    assert not hc.is_shim_invocation(argv, {}, frozen=True, command_line=raw)
    assert not hc.is_shim_invocation(
        argv[:5], env, frozen=True, command_line=SPACED + " --wx"
    )


def test_is_shim_invocation_fails_closed_when_raw_command_line_unavailable(monkeypatch):
    def broken():
        raise OSError("no GetCommandLineW")

    monkeypatch.setattr(hc, "_raw_command_line", broken)
    env = {hc.SHIM_ENV: "1"}
    assert not hc.is_shim_invocation(["D:\\Apps\\New", "folder"], env, frozen=True)


def test_entry_point_never_opens_the_gui_under_the_shim_flag(monkeypatch):
    # A process carrying the shim flag is VcXsrv's child: it must exit instead
    # of starting the GUI, even when it is not a recognised /c invocation.
    import runpy

    import pytest

    monkeypatch.setattr(hc.sys, "frozen", True, raising=False)
    monkeypatch.setenv(hc.SHIM_ENV, "1")
    monkeypatch.setattr(hc.sys, "argv", ["D:\\Apps\\New", "folder"])
    monkeypatch.setattr(hc, "_raw_command_line", lambda: SPACED + " --wx")
    with pytest.raises(SystemExit) as exc:
        runpy.run_module("hpc_gui.__main__", run_name="__main__")
    assert exc.value.code == 1


def test_run_shim_runs_real_cmd_hidden_and_returns_exit_code():
    seen = {}

    def fake_call(command, **kwargs):
        seen["command"] = command
        seen.update(kwargs)
        return 3

    # SystemRoot in the environment is ignored: cmd.exe comes from Windows.
    env = {"SystemRoot": "D:\\evil", hc.SHIM_ENV: "1", "COMSPEC": "C:\\app.exe"}
    code = hc.run_shim(
        '"C:\\app.exe" /c ' + XKB, environ=env, call=fake_call,
        system_directory=lambda: "C:\\Windows\\System32",
    )
    assert code == 3
    cmd = str(Path("C:\\Windows\\System32") / "cmd.exe")
    assert seen["command"] == f'"{cmd}" /d /c {XKB}'
    assert seen["creationflags"] == getattr(subprocess, "CREATE_NO_WINDOW", 0)
    # The child never sees the shim flag and gets the real cmd.exe back.
    assert hc.SHIM_ENV not in seen["env"]
    assert seen["env"]["COMSPEC"] == cmd


def test_run_shim_refuses_and_fails_closed():
    calls = []

    def record(*a, **k):
        calls.append(a)
        return 0

    assert hc.run_shim('"C:\\app.exe"', environ={}, call=record) == 1
    assert hc.run_shim('"C:\\app.exe" /c dir', environ={}, call=record) == 1
    assert calls == []

    def boom(*_a, **_k):
        raise OSError("no cmd")

    assert hc.run_shim('"C:\\app.exe" /c ' + XKB, environ={}, call=boom) == 1


def test_vcxsrv_environment_only_for_frozen_windows():
    base = {"PATH": "x"}
    env = hc.vcxsrv_environment(base, frozen=True, executable="C:\\app.exe", platform="nt")
    assert env["COMSPEC"] == "C:\\app.exe"
    assert env[hc.SHIM_ENV] == "1"
    assert env["PATH"] == "x"
    assert base == {"PATH": "x"}
    assert hc.vcxsrv_environment(base, frozen=False, executable="C:\\app.exe", platform="nt") is None
    assert hc.vcxsrv_environment(base, frozen=True, executable="C:\\app.exe", platform="posix") is None


def test_spawn_passes_shim_environment(monkeypatch, tmp_path):
    seen = {}

    def fake_popen(args, **kwargs):
        seen.update(kwargs)
        return object()

    monkeypatch.setattr(exl.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(exl, "vcxsrv_environment", lambda: {"COMSPEC": "C:\\app.exe"})
    exe = tmp_path / "vcxsrv.exe"
    exl.spawn_vcxsrv_process(exe, [str(exe), ":10"], log_path=tmp_path / "v.log")
    assert seen["env"] == {"COMSPEC": "C:\\app.exe"}


def test_base_args_never_show_modal_error_dialogs(tmp_path):
    args = exl.base_vcxsrv_args(tmp_path / "vcxsrv.exe", 10)
    assert "-silent-dup-error" in args
    assert args.index("-silent-dup-error") < args.index("-listen")
