"""Unit tests for DISPLAY parsing and xauth cookie lookup."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(ROOT / "tests"))

from hpc_gui.ssh.x11_target import (  # noqa: E402
    X11Target,
    parse_display,
    posix_target_from_environ,
    xauth_cookie,
)


@pytest.mark.unit
class TestParseDisplayPosix:
    @pytest.mark.parametrize(
        ("display", "kind", "host", "port", "path"),
        [
            (":0", "unix", "", 0, "/tmp/.X11-unix/X0"),
            (":0.0", "unix", "", 0, "/tmp/.X11-unix/X0"),
            (":10", "unix", "", 0, "/tmp/.X11-unix/X10"),
            ("unix:0", "unix", "", 0, "/tmp/.X11-unix/X0"),
            ("localhost:10.0", "tcp", "localhost", 6010, ""),
            ("localhost:0", "tcp", "localhost", 6000, ""),
            ("127.0.0.1:0", "tcp", "127.0.0.1", 6000, ""),
            ("myhost:3.0", "tcp", "myhost", 6003, ""),
            ("myhost:59535", "tcp", "myhost", 65535, ""),
            (
                "/private/tmp/com.apple.launchd.abc/org.xquartz:0",
                "unix",
                "",
                0,
                "/private/tmp/com.apple.launchd.abc/org.xquartz",
            ),
            (
                "/private/tmp/com.apple.launchd.abc/org.xquartz:0.0",
                "unix",
                "",
                0,
                "/private/tmp/com.apple.launchd.abc/org.xquartz",
            ),
        ],
    )
    def test_valid_displays(self, display, kind, host, port, path):
        target = parse_display(display, platform="posix")
        assert isinstance(target, X11Target)
        assert target.kind == kind
        assert target.host == host
        assert target.port == port
        assert target.path == path
        assert target.display_name == display

    def test_ipv6_brackets_are_stripped(self):
        target = parse_display("[::1]:0", platform="posix")
        assert target is not None
        assert (target.kind, target.host, target.port) == ("tcp", "::1", 6000)

    def test_ipv6_with_screen(self):
        target = parse_display("[::1]:10.0", platform="posix")
        assert target is not None
        assert (target.kind, target.host, target.port) == ("tcp", "::1", 6010)

    @pytest.mark.parametrize(
        "display",
        [
            "",
            "   ",
            "abc",
            ":",
            ":a",
            ":-1",
            "host:",
            "host:abc",
            "host:1.2.3",
            ":99999",  # 6000 + 99999 overflows TCP ports
            "myhost:59536",  # 6000 + 59536 = 65536 overflows
            "/no/colon/path",
            "/tmp/.X11-unix/X0",
            "host:0:0",
            "line\nbreak:0",
            "C:\\path:0",
            "C:/path:0",
            "C:\\Users\\x:0",
            "dir\\with\\backslash:0",
            "[::1]0",
            "[]:0",
        ],
    )
    def test_garbage_returns_none(self, display):
        assert parse_display(display, platform="posix") is None

    def test_windows_drive_path_rejected(self):
        assert parse_display("C:\\path:0", platform="posix") is None
        assert parse_display("C:\\path:0", platform="nt") is None
        assert parse_display("C:/path:0", platform="nt") is None

    def test_non_string_returns_none(self):
        assert parse_display(None) is None
        assert parse_display(0) is None


@pytest.mark.unit
class TestParseDisplayWindows:
    def test_bare_display_maps_to_loopback_tcp(self):
        target = parse_display(":0", platform="nt")
        assert target is not None
        assert (target.kind, target.host, target.port) == ("tcp", "127.0.0.1", 6000)

    def test_bare_display_with_screen_maps_to_tcp(self):
        target = parse_display(":10.0", platform="nt")
        assert target is not None
        assert (target.kind, target.host, target.port) == ("tcp", "127.0.0.1", 6010)

    def test_unix_prefix_maps_to_loopback_tcp(self):
        target = parse_display("unix:0", platform="nt")
        assert target is not None
        assert (target.kind, target.host, target.port) == ("tcp", "127.0.0.1", 6000)

    def test_remote_host_stays_tcp(self):
        target = parse_display("myhost:3.0", platform="nt")
        assert target is not None
        assert (target.kind, target.host, target.port) == ("tcp", "myhost", 6003)

    def test_ipv6_brackets_stripped_on_windows(self):
        target = parse_display("[::1]:0", platform="nt")
        assert target is not None
        assert (target.kind, target.host, target.port) == ("tcp", "::1", 6000)

    def test_drive_path_rejected_on_windows(self):
        assert parse_display("C:\\path:0", platform="nt") is None


def _completed(returncode=0, stdout=""):
    return subprocess.CompletedProcess(
        args=["xauth", "list", ":0"], returncode=returncode, stdout=stdout
    )


def _run_with(stdout="", returncode=0):
    def run(*args, **kwargs):
        return _completed(returncode, stdout)

    return run


def _run_raising():
    def run(*args, **kwargs):
        raise FileNotFoundError("no xauth")

    return run


@pytest.mark.unit
class TestXauthCookie:
    def test_parses_mit_magic_cookie(self):
        cookie_hex = "a" * 32
        run = _run_with(f"myhost/unix:10  MIT-MAGIC-COOKIE-1  {cookie_hex}\n")
        assert xauth_cookie(":10", run=run) == bytes.fromhex(cookie_hex)

    def test_skips_other_entries(self):
        cookie_hex = "b" * 32
        body = (
            "myhost/unix:10  XDM-AUTHORIZATION-1  00112233\n"
            f"myhost/unix:10  MIT-MAGIC-COOKIE-1  {cookie_hex}\n"
        )
        run = _run_with(body)
        assert xauth_cookie(":10", run=run) == bytes.fromhex(cookie_hex)

    @pytest.mark.parametrize("failure", ["nonzero", "raises", "missing", "badhex", "empty"])
    def test_any_failure_returns_none(self, failure):
        if failure == "nonzero":
            run = _run_with("", returncode=1)
        elif failure == "raises":
            run = _run_raising()
        elif failure == "missing":
            run = _run_with("no entries here\n")
        elif failure == "badhex":
            run = _run_with("h/unix:0  MIT-MAGIC-COOKIE-1  zzzz\n")
        else:
            run = _run_with("")
        assert xauth_cookie(":0", run=run) is None

    def test_empty_display_returns_none_without_running(self):
        def run(*a, **k):  # pragma: no cover - must not be called
            raise AssertionError("xauth must not run without a display")

        assert xauth_cookie("  ", run=run) is None


@pytest.mark.unit
class TestPosixTarget:
    def test_builds_unix_target_with_cookie(self):
        cookie_hex = "c" * 32
        run = _run_with(f"h/unix:0  MIT-MAGIC-COOKIE-1  {cookie_hex}\n")
        target = posix_target_from_environ({"DISPLAY": ":0"}, run=run)
        assert target is not None
        assert target.kind == "unix"
        assert target.path == "/tmp/.X11-unix/X0"
        assert target.cookie == bytes.fromhex(cookie_hex)

    def test_fills_xauthority_and_xauth_exe(self):
        cookie_hex = "d" * 32
        run = _run_with(f"h/unix:10  MIT-MAGIC-COOKIE-1  {cookie_hex}\n")
        target = posix_target_from_environ(
            {"DISPLAY": "localhost:10", "XAUTHORITY": "/tmp/trusted-xauth"},
            run=run,
        )
        assert target is not None
        assert target.xauthority == "/tmp/trusted-xauth"
        assert target.xauth_exe == "xauth"

    def test_empty_xauthority_when_unset(self):
        cookie_hex = "e" * 32
        run = _run_with(f"h/unix:10  MIT-MAGIC-COOKIE-1  {cookie_hex}\n")
        target = posix_target_from_environ({"DISPLAY": "localhost:10"}, run=run)
        assert target is not None
        assert target.xauthority == ""
        assert target.xauth_exe == "xauth"

    def test_missing_cookie_returns_none_fail_closed(self):
        run = _run_with("", returncode=1)
        assert posix_target_from_environ({"DISPLAY": "localhost:10.0"}, run=run) is None

    def test_empty_cookie_output_returns_none(self):
        run = _run_with("")
        assert posix_target_from_environ({"DISPLAY": ":0"}, run=run) is None

    @pytest.mark.parametrize("environ", [{}, {"DISPLAY": ""}, {"DISPLAY": "garbage!!"}])
    def test_no_usable_display_returns_none(self, environ):
        def run(*a, **k):  # pragma: no cover - must not be called
            raise AssertionError("xauth must not run without a valid display")

        assert posix_target_from_environ(environ, run=run) is None
