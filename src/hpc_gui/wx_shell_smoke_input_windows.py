"""Foreground-verified Win32 input for the packaged WebView2 terminal."""

from __future__ import annotations

from .wx_shell_smoke_input_focus import wait_for_xterm_dom_focus


def verify_windows_desktop_unlocked(user32, diagnostic, stage):
    """Allow input only on the user's Default desktop; fail closed otherwise."""
    import ctypes
    from ctypes import wintypes

    desktop = None
    try:
        open_desktop = user32.OpenInputDesktop
        open_desktop.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        open_desktop.restype = wintypes.HANDLE
        desktop = open_desktop(0, False, 0x0001)  # DESKTOP_READOBJECTS
        if not desktop:
            raise OSError("active input desktop unavailable")

        get_info = user32.GetUserObjectInformationW
        get_info.argtypes = (
            wintypes.HANDLE,
            wintypes.INT,
            ctypes.c_void_p,
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
        )
        get_info.restype = wintypes.BOOL
        name = ctypes.create_unicode_buffer(128)
        required = wintypes.DWORD()
        if not get_info(desktop, 2, name, ctypes.sizeof(name), ctypes.byref(required)):
            raise OSError("active input desktop name unavailable")

        desktop_name = name.value
        if not desktop_name:
            raise OSError("active input desktop name empty")
        unlocked = desktop_name.casefold() == "default"
        diagnostic.update(
            desktop_lock_state="unlocked" if unlocked else "locked",
            desktop_lock_check_stage=stage,
            desktop_lock_check_source="win32-input-desktop",
        )
        return unlocked
    except (AttributeError, OSError, TypeError, ValueError):
        diagnostic.update(
            desktop_lock_state="unknown",
            desktop_lock_check_stage=stage,
            desktop_lock_check_source="win32-input-desktop",
            desktop_lock_check_error="input_desktop_status_unavailable",
        )
        return False
    finally:
        if desktop:
            try:
                user32.CloseDesktop(desktop)
            except (AttributeError, OSError, TypeError):
                pass


def _desktop_input_error(diagnostic):
    state = diagnostic.get("desktop_lock_state")
    return "keyboard_input:desktop_locked" if state == "locked" else "keyboard_input:desktop_lock_unverified"


def send_windows_smoke_text(frame, panel, wx_module, diagnostic, text):
    """Click the active terminal and verify focus before sending keyboard input."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.restype = wintypes.HWND
    frame_handle = int(frame.GetHandle())
    current_thread = ctypes.windll.kernel32.GetCurrentThreadId()
    foreground_thread = user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
    attached = bool(
        foreground_thread
        and foreground_thread != current_thread
        and user32.AttachThreadInput(current_thread, foreground_thread, True)
    )
    try:
        user32.ShowWindow(frame_handle, 9)
        user32.BringWindowToTop(frame_handle)
        diagnostic["foreground_request_accepted"] = bool(
            user32.SetForegroundWindow(frame_handle)
        )
        user32.SetFocus(frame_handle)
    finally:
        if attached:
            user32.AttachThreadInput(current_thread, foreground_thread, False)
    if int(user32.GetForegroundWindow()) != frame_handle:
        diagnostic["foreground_matches_frame"] = False
        return False, "keyboard_input:foreground_lost"
    diagnostic["foreground_matches_frame"] = True
    if not verify_windows_desktop_unlocked(user32, diagnostic, "before_click"):
        return False, _desktop_input_error(diagnostic)

    class _KeyboardInput(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class _MouseInput(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class _InputUnion(ctypes.Union):
        _fields_ = [("mi", _MouseInput), ("ki", _KeyboardInput)]

    class _Input(ctypes.Structure):
        _anonymous_ = ("data",)
        _fields_ = [("type", wintypes.DWORD), ("data", _InputUnion)]

    keyup = 0x0002
    unicode_key = 0x0004
    events = []
    for char in text:
        down = _Input(1, _InputUnion(ki=_KeyboardInput(0, ord(char), unicode_key, 0, 0)))
        up = _Input(1, _InputUnion(ki=_KeyboardInput(0, ord(char), unicode_key | keyup, 0, 0)))
        events.extend((down, up))
    events.extend(
        (
            _Input(1, _InputUnion(ki=_KeyboardInput(0, 0x1C, 0x0008, 0, 0))),
            _Input(1, _InputUnion(ki=_KeyboardInput(0, 0x1C, keyup | 0x0008, 0, 0))),
        )
    )
    send_input = user32.SendInput
    send_input.argtypes = (wintypes.UINT, ctypes.POINTER(_Input), ctypes.c_int)
    send_input.restype = wintypes.UINT
    size = panel._webview.GetClientSize()
    click_point = panel._webview.ClientToScreen(
        wx_module.Point(size.width // 2, size.height // 2)
    )
    diagnostic.update(
        terminal_client_size=[size.width, size.height],
        terminal_click=[click_point.x, click_point.y],
    )
    user32.SetCursorPos.argtypes = (wintypes.INT, wintypes.INT)
    if not user32.SetCursorPos(click_point.x, click_point.y):
        return False, "keyboard_input:could_not_position_terminal_click"
    mouse_events = (_Input * 2)(
        _Input(0, _InputUnion(mi=_MouseInput(0, 0, 0, 0x0002, 0, 0))),
        _Input(0, _InputUnion(mi=_MouseInput(0, 0, 0, 0x0004, 0, 0))),
    )
    mouse_sent = send_input(2, mouse_events, ctypes.sizeof(_Input))
    diagnostic["click_events"] = int(mouse_sent)
    if mouse_sent != 2:
        return False, "keyboard_input:terminal_click_send_failed"
    wx_module.Yield()
    if int(user32.GetForegroundWindow()) != frame_handle:
        return False, "keyboard_input:foreground_lost_after_terminal_click"
    focus = wait_for_xterm_dom_focus(panel, wx_module)
    diagnostic["webview_dom_focus"] = focus
    diagnostic["webview_dom_focus_readback"] = (
        "confirmed" if focus is not None else "not-confirmed"
    )
    try:
        focus_window = wx_module.Window.FindFocus()
        parent = focus_window
        while parent is not None and parent is not panel:
            parent = parent.GetParent()
        diagnostic["wx_focus_type"] = type(focus_window).__name__ if focus_window else None
        diagnostic["wx_focus_within_terminal_panel"] = parent is panel
    except Exception:
        diagnostic["wx_focus_readback"] = "unavailable"
    if focus is None:
        return False, "keyboard_input:terminal_dom_focus_not_confirmed"
    if int(user32.GetForegroundWindow()) != frame_handle:
        return False, "keyboard_input:foreground_lost_before_input"
    if not verify_windows_desktop_unlocked(user32, diagnostic, "before_type"):
        return False, _desktop_input_error(diagnostic)

    input_array = (_Input * len(events))(*events)
    sent = send_input(len(events), input_array, ctypes.sizeof(_Input))
    diagnostic.update(
        input_method="Win32 SendInput",
        terminal_click=[click_point.x, click_point.y],
        click_events=int(mouse_sent),
        sendinput_events=int(sent),
    )
    return sent == len(events), None if sent == len(events) else "keyboard_input:partial_send"
