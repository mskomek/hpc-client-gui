"""Foreground-verified XTest input for the packaged wx terminal on X11."""

from __future__ import annotations

import ctypes
import ctypes.util
import os
import shutil
import subprocess

from . import wx_shell_smoke_x11_guard


def pointer_hit_path_contains_active_window(pointer_window, active_window, hit_path):
    """Require the observed root child and active app frame in one hit path."""
    def parse_window_id(value):
        return value if isinstance(value, int) else int(value, 0)

    try:
        pointer_id = parse_window_id(pointer_window)
        active_id = parse_window_id(active_window)
        path = [parse_window_id(window_id) for window_id in hit_path]
    except (TypeError, ValueError):
        return False
    return bool(path) and path[0] == pointer_id and active_id in path


def _x11_pointer_hit_path(expected_x, expected_y):
    """Return the root-to-leaf X11 hit path, or None when it is unverifiable."""
    try:
        x11 = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
    except OSError:
        return None

    display_type = ctypes.c_void_p
    window_type = ctypes.c_ulong
    x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
    x11.XOpenDisplay.restype = display_type
    display = x11.XOpenDisplay(None)
    if not display:
        return None

    try:
        x11.XDefaultScreen.argtypes = [display_type]
        x11.XDefaultScreen.restype = ctypes.c_int
        x11.XRootWindow.argtypes = [display_type, ctypes.c_int]
        x11.XRootWindow.restype = window_type
        x11.XQueryPointer.argtypes = [
            display_type,
            window_type,
            ctypes.POINTER(window_type),
            ctypes.POINTER(window_type),
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_uint),
        ]
        x11.XQueryPointer.restype = ctypes.c_int
        x11.XCloseDisplay.argtypes = [display_type]
        x11.XCloseDisplay.restype = ctypes.c_int

        root = x11.XRootWindow(display, x11.XDefaultScreen(display))
        current = root
        path = []
        seen = {int(root)}
        for _ in range(64):
            root_return = window_type()
            child_return = window_type()
            root_x = ctypes.c_int()
            root_y = ctypes.c_int()
            window_x = ctypes.c_int()
            window_y = ctypes.c_int()
            mask = ctypes.c_uint()
            found = x11.XQueryPointer(
                display,
                current,
                ctypes.byref(root_return),
                ctypes.byref(child_return),
                ctypes.byref(root_x),
                ctypes.byref(root_y),
                ctypes.byref(window_x),
                ctypes.byref(window_y),
                ctypes.byref(mask),
            )
            if not found or (root_x.value, root_y.value) != (expected_x, expected_y):
                return None
            child = int(child_return.value)
            if not child:
                return path or None
            if child in seen:
                return None
            path.append(child)
            seen.add(child)
            current = window_type(child)
        return None
    except (AttributeError, OSError, TypeError, ValueError):
        return None
    finally:
        x11.XCloseDisplay(display)


def activate_own_x11_frame(diagnostic):
    """Focus only this process's visible X11 window and verify it became active."""
    diagnostic.update(
        foreground_request_accepted=False,
        foreground_matches_frame=False,
        foreground_method="xdotool/windowfocus",
    )
    xdotool = shutil.which("xdotool")
    if not xdotool:
        diagnostic["foreground_check_error"] = "xdotool_unavailable"
        return False
    try:
        windows = subprocess.run(
            [xdotool, "search", "--onlyvisible", "--pid", str(os.getpid())],
            capture_output=True, text=True, timeout=3, check=False,
        )
        if windows.returncode != 0:
            diagnostic["foreground_check_error"] = "own_window_search_failed"
            return False
        for window_id in windows.stdout.splitlines():
            raised = subprocess.run(
                [xdotool, "windowraise", window_id],
                capture_output=True, text=True, timeout=3, check=False,
            )
            focused = subprocess.run(
                [xdotool, "windowfocus", "--sync", window_id],
                capture_output=True, text=True, timeout=3, check=False,
            )
            active = subprocess.run(
                [xdotool, "getactivewindow"],
                capture_output=True, text=True, timeout=3, check=False,
            )
            if (
                raised.returncode == 0 and focused.returncode == 0
                and active.returncode == 0 and active.stdout.strip() == window_id
            ):
                diagnostic.update(
                    foreground_request_accepted=True,
                    foreground_matches_frame=True,
                    foreground_method="xdotool/windowfocus",
                    foreground_window_id=window_id,
                )
                return True
        diagnostic["foreground_check_error"] = "own_window_not_active"
    except (OSError, subprocess.TimeoutExpired):
        diagnostic["foreground_check_error"] = "x11_focus_command_failed"
    return False


def send_x11_smoke_text(diagnostic, text, panel, wx_module):
    """Click the terminal and send XTest keys only to the verified foreground."""
    if not wx_shell_smoke_x11_guard.verify_desktop_unlocked(diagnostic, "before_pointer"):
        state = diagnostic.get("desktop_lock_state")
        error = "desktop_locked" if state == "locked" else "desktop_lock_unverified"
        return False, f"keyboard_input:{error}"
    xdotool = shutil.which("xdotool")
    window_id = diagnostic.get("foreground_window_id")
    if not xdotool or not window_id:
        return False, "keyboard_input:x11_target_unavailable"

    def run(*arguments):
        return subprocess.run(
            [xdotool, *arguments], capture_output=True, text=True,
            timeout=3, check=False,
        )

    def is_active(stage):
        active = run("getactivewindow")
        if active.returncode == 0 and active.stdout.strip() == window_id:
            return True
        diagnostic["foreground_check_error"] = f"own_window_lost_{stage}"
        return False

    if not is_active("before_input"):
        return False, "keyboard_input:foreground_lost"
    webview = getattr(panel, "_webview", None)
    if webview is None or not callable(getattr(webview, "IsShownOnScreen", None)):
        return False, "keyboard_input:terminal_webview_unavailable"
    if not webview.IsShownOnScreen():
        return False, "keyboard_input:terminal_webview_not_visible"
    size = webview.GetClientSize()
    if size.width <= 0 or size.height <= 0:
        return False, "keyboard_input:terminal_webview_has_no_area"
    point = webview.ClientToScreen(wx_module.Point(size.width // 2, size.height // 2))
    moved = run("mousemove", str(point.x), str(point.y))
    diagnostic["x11_pointer_move_returncode"] = moved.returncode
    if moved.returncode != 0:
        diagnostic["x11_input_error"] = "terminal_pointer_move_failed"
        return False, "keyboard_input:terminal_pointer_move_failed"
    location = run("getmouselocation", "--shell")
    pointer = {}
    for line in location.stdout.splitlines():
        key, separator, value = line.partition("=")
        if separator:
            pointer[key] = value
    if pointer.get("X") != str(point.x) or pointer.get("Y") != str(point.y):
        diagnostic["x11_pointer_location"] = [pointer.get("X"), pointer.get("Y")]
        diagnostic["x11_input_error"] = "terminal_pointer_position_mismatch"
        return False, "keyboard_input:terminal_pointer_position_mismatch"
    pointer_window = pointer.get("WINDOW")
    if location.returncode != 0 or not pointer_window:
        diagnostic["x11_input_error"] = "terminal_pointer_target_unavailable"
        return False, "keyboard_input:terminal_pointer_target_unavailable"
    pointer_pid = run("getwindowpid", pointer_window)
    pointer_path = _x11_pointer_hit_path(point.x, point.y)
    diagnostic["x11_pointer_window_id"] = pointer_window
    diagnostic["x11_pointer_window_pid"] = (
        pointer_pid.stdout.strip() if pointer_pid.returncode == 0 else None
    )
    diagnostic["x11_pointer_hit_path"] = (
        [f"0x{window_id:x}" for window_id in pointer_path]
        if pointer_path
        else []
    )
    if not pointer_hit_path_contains_active_window(
        pointer_window, window_id, pointer_path
    ):
        diagnostic["x11_pointer_target_in_active_frame"] = False
        diagnostic["x11_input_error"] = "terminal_pointer_outside_own_process"
        return False, "keyboard_input:terminal_pointer_outside_own_process"
    diagnostic["x11_pointer_target_in_active_frame"] = True
    if not is_active("before_click"):
        return False, "keyboard_input:foreground_lost_before_terminal_click"
    if not wx_shell_smoke_x11_guard.verify_desktop_unlocked(diagnostic, "before_click"):
        state = diagnostic.get("desktop_lock_state")
        error = "desktop_locked" if state == "locked" else "desktop_lock_unverified"
        return False, f"keyboard_input:{error}"
    clicked = run("click", "--clearmodifiers", "1")
    if clicked.returncode != 0:
        diagnostic["x11_input_error"] = "terminal_click_failed"
        return False, "keyboard_input:terminal_click_failed"
    wx_module.Yield()
    diagnostic["terminal_click"] = [point.x, point.y]
    if not is_active("after_terminal_click"):
        return False, "keyboard_input:foreground_lost_after_terminal_click"

    diagnostic["webview_dom_focus_readback"] = "not_required_for_x11"
    if not is_active("before_keyboard_input"):
        return False, "keyboard_input:foreground_lost_before_input"
    if not wx_shell_smoke_x11_guard.verify_desktop_unlocked(diagnostic, "before_type"):
        state = diagnostic.get("desktop_lock_state")
        error = "desktop_locked" if state == "locked" else "desktop_lock_unverified"
        return False, f"keyboard_input:{error}"
    typed = run("type", "--clearmodifiers", "--delay", "25", text)
    diagnostic.update(input_method="xdotool X11/XTest", x11_type_returncode=typed.returncode)
    if typed.returncode != 0:
        diagnostic["x11_input_error"] = "terminal_type_failed"
        return False, "keyboard_input:x11_type_failed"
    if not is_active("after_type"):
        return False, "keyboard_input:foreground_lost_after_type"
    if not wx_shell_smoke_x11_guard.verify_desktop_unlocked(diagnostic, "before_return"):
        state = diagnostic.get("desktop_lock_state")
        error = "desktop_locked" if state == "locked" else "desktop_lock_unverified"
        return False, f"keyboard_input:{error}"
    returned = run("key", "--clearmodifiers", "Return")
    diagnostic["x11_return_returncode"] = returned.returncode
    if returned.returncode != 0:
        diagnostic["x11_input_error"] = "terminal_return_failed"
        return False, "keyboard_input:x11_return_failed"
    if not is_active("after_return"):
        return False, "keyboard_input:foreground_lost_after_return"
    return True, None
