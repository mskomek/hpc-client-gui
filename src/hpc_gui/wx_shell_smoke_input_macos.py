"""macOS activation request and verified foreground keyboard smoke input."""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time
from pathlib import Path

from hpc_gui.wx_shell_smoke_input_focus import wait_for_xterm_dom_focus
from hpc_gui.wx_shell_smoke_input_events import send_smoke_text


def _macos_application_bundle() -> Path:
    executable = Path(sys.executable).resolve()
    for parent in executable.parents:
        if parent.suffix.lower() == ".app":
            return parent
    raise RuntimeError("packaged macOS application bundle is unavailable")


def _request_launch_services_activation() -> str:
    result = subprocess.run(
        ["/usr/bin/open", "-a", str(_macos_application_bundle())],
        check=False,
        capture_output=True,
        text=True,
        timeout=10,
    )
    if result.returncode:
        raise RuntimeError(f"Launch Services activation failed ({result.returncode})")
    return "LaunchServices.open"


def _ensure_regular_activation_policy(objc, application) -> dict[str, int]:
    """Make the packaged GUI eligible for foreground activation."""
    policy = int(
        _send_message(objc, application, "activationPolicy", ctypes.c_long)
    )
    if policy == 0:
        return {"before": policy, "after": policy}
    changed = _send_message(
        objc,
        application,
        "setActivationPolicy:",
        ctypes.c_bool,
        (ctypes.c_long,),
        (0,),
    )
    if not changed:
        raise RuntimeError(f"NSApplication activation policy {policy} could not become regular")
    return {"before": policy, "after": 0}


def request_macos_application_activation() -> tuple[
    bool, str, str | None, dict[str, int] | None
]:
    """Ask Cocoa to activate this process without assuming the request worked."""
    method = "NSApplication.activate"
    activation_policy = None
    try:
        ctypes.CDLL("/System/Library/Frameworks/AppKit.framework/AppKit")
        objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
        objc.objc_getClass.argtypes = (ctypes.c_char_p,)
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = (ctypes.c_char_p,)
        objc.sel_registerName.restype = ctypes.c_void_p
        application_class = objc.objc_getClass(b"NSApplication")
        if not application_class:
            raise RuntimeError("NSApplication class is unavailable")
        application = _send_message(objc, application_class, "sharedApplication", ctypes.c_void_p)
        if not application:
            raise RuntimeError("NSApplication instance is unavailable")
        activation_policy = _ensure_regular_activation_policy(objc, application)
        if os.environ.get("GITHUB_ACTIONS", "").lower() == "true":
            method = _request_launch_services_activation()
        else:
            activate_selector = objc.sel_registerName(b"activate")
            responds = _send_message(
                objc,
                application,
                "respondsToSelector:",
                ctypes.c_bool,
                (ctypes.c_void_p,),
                (activate_selector,),
            )
            if responds:
                _send_message(objc, application, "activate", None)
            else:
                method = "NSApplication.activateIgnoringOtherApps"
                _send_message(
                    objc,
                    application,
                    "activateIgnoringOtherApps:",
                    None,
                    (ctypes.c_bool,),
                    (True,),
                )
        return True, method, None, activation_policy
    except Exception as exc:
        return False, method, f"{type(exc).__name__}: {exc}", activation_policy


def _send_message(objc, receiver, selector_name, result_type, argument_types=(), arguments=()):
    selector = objc.sel_registerName(selector_name.encode("ascii"))
    address = ctypes.cast(objc.objc_msgSend, ctypes.c_void_p).value
    if not address:
        raise RuntimeError("Objective-C message dispatcher is unavailable")
    function_type = ctypes.CFUNCTYPE(
        result_type, ctypes.c_void_p, ctypes.c_void_p, *argument_types
    )
    return function_type(address)(receiver, selector, *arguments)


def _click_terminal_to_focus(panel, wx_module):
    webview = getattr(panel, "_webview", None)
    if webview is None:
        return False, "webview_unavailable"
    try:
        size = webview.GetClientSize()
        if size.width <= 0 or size.height <= 0:
            return False, "webview_empty"
        point = webview.ClientToScreen(wx_module.Point(size.width // 2, size.height // 2))
        mouse = wx_module.UIActionSimulator()
        if not mouse.MouseMove(point):
            return False, "mouse_move_failed"
        wx_module.Yield()
        if not mouse.MouseClick(wx_module.MOUSE_BTN_LEFT):
            return False, "mouse_click_failed"
        wx_module.Yield()
        return True, None
    except Exception as exc:
        return False, type(exc).__name__


def send_macos_smoke_text(frame, panel, wx_module, text: str, *, timeout_s: float = 3.0):
    """Send simulated keys only after Cocoa activation and active-frame readback."""
    accepted, method, request_error, activation_policy = request_macos_application_activation()
    diagnostic = {
        "foreground_request_accepted": accepted,
        "foreground_matches_frame": False,
        "foreground_method": method,
    }
    if request_error:
        diagnostic["foreground_request_error"] = request_error
    if activation_policy is not None:
        diagnostic["activation_policy"] = activation_policy
    if not accepted:
        return False, "keyboard_input:foreground_not_confirmed", diagnostic

    try:
        frame.Raise()
        panel.hpc_focus()
    except Exception as exc:
        diagnostic["foreground_raise_error"] = type(exc).__name__
        return False, "keyboard_input:foreground_not_confirmed", diagnostic

    deadline = time.monotonic() + max(0.0, timeout_s)
    while True:
        try:
            wx_module.Yield()
            active = bool(frame.IsActive())
        except Exception as exc:
            diagnostic["foreground_check_error"] = type(exc).__name__
            active = False
        if active:
            diagnostic["foreground_matches_frame"] = True
            break
        if time.monotonic() >= deadline:
            break
        wx_module.MilliSleep(25)

    if not diagnostic["foreground_matches_frame"]:
        return False, "keyboard_input:foreground_not_confirmed", diagnostic
    focus = wait_for_xterm_dom_focus(panel, wx_module)
    if focus is None:
        clicked, click_error = _click_terminal_to_focus(panel, wx_module)
        diagnostic["terminal_focus_click"] = "sent" if clicked else "failed"
        if click_error:
            diagnostic["terminal_focus_click_error"] = click_error
        if clicked:
            panel.hpc_focus()
            focus = wait_for_xterm_dom_focus(panel, wx_module)
    diagnostic["webview_dom_focus"] = focus
    diagnostic["webview_dom_focus_readback"] = (
        "confirmed" if focus is not None else "not-confirmed"
    )
    if focus is None:
        return False, "keyboard_input:terminal_dom_focus_not_confirmed", diagnostic
    if not frame.IsActive():
        diagnostic["foreground_matches_frame"] = False
        return False, "keyboard_input:foreground_lost_before_input", diagnostic
    keyboard = wx_module.UIActionSimulator()
    sent = send_smoke_text(keyboard, wx_module, text)
    if not sent:
        return False, "keyboard_input:SendInput returned a partial/failed event count", diagnostic
    return True, None, diagnostic
