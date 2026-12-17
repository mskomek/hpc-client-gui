"""Run VcXsrv's helper commands without flashing a console window.

VcXsrv is a GUI program without a console. At every start it compiles the
keyboard map with ``system()``, which runs ``%COMSPEC% /c xkbcomp ...``. A
console program started from a process without a console gets a new, visible
console window, so a cmd or Terminal window flashes on the desktop.

The packaged (windowed) application therefore starts VcXsrv with ``COMSPEC``
pointing at its own executable and ``HPC_GUI_HIDDEN_COMSPEC=1``. When the
executable is started that way with ``/c``, :func:`run_shim` passes the
command to the real ``cmd.exe`` with ``CREATE_NO_WINDOW`` and exits with its
exit code. No wx or app code is imported on that path.

Source runs (``python -m hpc_gui``) cannot do this, because the interpreter
would treat ``/c`` as a script path; they keep the default ``COMSPEC``.
"""

from __future__ import annotations

import os
import subprocess
import sys
from typing import Callable, Mapping

SHIM_ENV = "HPC_GUI_HIDDEN_COMSPEC"


def _system_directory() -> str:
    """The real System32 directory from Windows, never from the environment."""
    try:
        import ctypes

        buffer = ctypes.create_unicode_buffer(520)
        length = ctypes.windll.kernel32.GetSystemDirectoryW(buffer, len(buffer))
        if 0 < length < len(buffer):
            return buffer.value
    except Exception:
        pass
    return r"C:\Windows\System32"


def real_cmd_exe(system_directory: Callable[[], str] = _system_directory) -> str:
    return os.path.join(system_directory(), "cmd.exe")


def vcxsrv_environment(
    environ: Mapping[str, str] | None = None,
    *,
    frozen: bool | None = None,
    executable: str | None = None,
    platform: str | None = None,
) -> dict[str, str] | None:
    """Environment for the VcXsrv process, or None to inherit unchanged."""
    if (platform or os.name) != "nt":
        return None
    if not (getattr(sys, "frozen", False) if frozen is None else frozen):
        return None
    exe = executable or sys.executable
    if not exe:
        return None
    env = dict(os.environ if environ is None else environ)
    env["COMSPEC"] = exe
    env[SHIM_ENV] = "1"
    return env


def is_shim_invocation(
    argv: list[str],
    environ: Mapping[str, str] | None = None,
    *,
    frozen: bool | None = None,
    command_line: str | None = None,
) -> bool:
    """True only for the packaged app started by VcXsrv through COMSPEC.

    ``system()`` does not quote ``%COMSPEC%``, so when the application is
    installed in a folder with spaces the C runtime splits its own path and
    ``argv[1]`` is a path fragment, not ``/c``. The raw command line is
    therefore checked too, with our exact executable path stripped first.
    """
    env = os.environ if environ is None else environ
    is_frozen = bool(getattr(sys, "frozen", False)) if frozen is None else frozen
    if not (is_frozen and env.get(SHIM_ENV) == "1"):
        return False
    if len(argv) >= 2 and argv[1].lower() == "/c":
        return True
    try:
        raw = _raw_command_line() if command_line is None else command_line
    except Exception:
        return False
    return command_after_c(raw) is not None


def command_after_c(command_line: str, program: str | None = None) -> str | None:
    """Return the text after the ``/c`` switch of a raw Windows command line.

    The first token is the program (quoted or not; the CRT's ``system()``
    does not quote it). Everything after ``/c`` and one following space is
    passed on verbatim, so ``cmd.exe`` sees the same quoting as before.
    """
    text = command_line.lstrip()
    exe = program if program is not None else (sys.executable or "")
    if text.startswith('"'):
        end = text.find('"', 1)
        if end < 0:
            return None
        rest = text[end + 1:]
    elif exe and text.lower().startswith(exe.lower()):
        # system() does not quote the program, and its path may contain
        # spaces (or even " /c"), so strip our own known path exactly.
        rest = text[len(exe):]
    else:
        index = text.find(" ")
        if index < 0:
            return None
        rest = text[index:]
    rest = rest.lstrip()
    if rest[:2].lower() != "/c" or rest[2:3] not in ("", " "):
        return None
    rest = rest[3:]
    return rest if rest.strip() else None


def is_xkbcomp_command(command: str) -> bool:
    """Only VcXsrv's keymap compiler call is allowed through the shim."""
    text = command.lstrip().lstrip('"')
    end = text.find('"')
    program = text[:end] if end >= 0 else text.split(" ", 1)[0]
    name = program.replace("/", "\\").rsplit("\\", 1)[-1].lower()
    return name in ("xkbcomp", "xkbcomp.exe") and " -xkm " in command


def _raw_command_line() -> str:
    import ctypes

    getter = ctypes.windll.kernel32.GetCommandLineW
    getter.restype = ctypes.c_wchar_p
    return getter() or ""


def run_shim(
    command_line: str | None = None,
    environ: Mapping[str, str] | None = None,
    call: Callable[..., int] = subprocess.call,
    system_directory: Callable[[], str] = _system_directory,
) -> int:
    """Run ``cmd.exe /d /c <command>`` without a window; return its exit code."""
    rest = command_after_c(_raw_command_line() if command_line is None else command_line)
    if rest is None or not is_xkbcomp_command(rest):
        _report("refused a command that is not VcXsrv's xkbcomp call")
        return 1
    env = dict(os.environ if environ is None else environ)
    env.pop(SHIM_ENV, None)
    cmd_exe = real_cmd_exe(system_directory)
    env["COMSPEC"] = cmd_exe
    try:
        return int(
            call(
                f'"{cmd_exe}" /d /c {rest}',
                env=env,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        )
    except Exception as exc:
        _report(f"could not run cmd.exe: {exc.__class__.__name__}")
        return 1


def _report(message: str) -> None:
    """Best effort: VcXsrv sends our stderr to its per-display log."""
    try:
        if sys.stderr is not None:
            sys.stderr.write(f"hpc-client-gui COMSPEC shim: {message}\n")
    except Exception:
        pass


__all__ = [
    "SHIM_ENV",
    "command_after_c",
    "is_shim_invocation",
    "is_xkbcomp_command",
    "real_cmd_exe",
    "run_shim",
    "vcxsrv_environment",
]
