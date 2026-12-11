"""wx-free X11 setup guide content (piece 3 fix round).

Pure text building and local-state description so the dialog stays small and
unit tests can exercise every platform body without wx. All links live in
``services.x11_setup_links``; no URL appears inside translated text.
"""

from __future__ import annotations

import os
import shutil
import sys
from typing import Callable


def current_x11_platform() -> str:
    """Return ``windows`` | ``macos`` | ``linux`` for the guide text."""
    try:
        platform = sys.platform or ""
    except Exception:
        platform = ""
    lowered = platform.lower()
    if lowered.startswith("win"):
        return "windows"
    if lowered == "darwin" or "darwin" in lowered:
        return "macos"
    return "linux"


def download_url_for_platform(platform: str) -> str | None:
    """Return the relevant download URL, or None when there is none."""
    from hpc_gui.services.x11_setup_links import VCXSRV_RELEASES_URL, XQUARTZ_URL

    if platform == "macos":
        return XQUARTZ_URL
    if platform == "windows":
        return VCXSRV_RELEASES_URL
    return None


def describe_local_state(
    platform: str,
    *,
    status_provider: Callable[[], object] | None = None,
    environ: dict | None = None,
    which: Callable[[str], str | None] | None = None,
) -> dict:
    """Summarise the local X server state (test seam; no wx).

    Must run on a worker thread: the Windows branch reads the embedded
    server status, which probes the filesystem for executables.
    """
    env = environ if environ is not None else os.environ
    which_fn = which or shutil.which
    if platform == "windows":
        provider = status_provider
        if provider is None:
            try:
                from hpc_gui.services.embedded_xserver import get_embedded_xserver

                provider = get_embedded_xserver().status
            except Exception:
                provider = None
        try:
            status = provider() if provider is not None else None
        except Exception:
            status = None
        available = bool(getattr(status, "available", False)) if status is not None else False
        return {
            "platform": platform,
            "available": available,
            "source": getattr(status, "source", None) if status is not None else None,
            "running": bool(getattr(status, "running", False)) if status is not None else False,
            "last_error": str(getattr(status, "last_error", "") or "") if status is not None else "",
        }
    try:
        display = str((env.get("DISPLAY", "") if hasattr(env, "get") else "") or "").strip()
    except Exception:
        display = ""
    try:
        has_xauth = bool(which_fn("xauth"))
    except Exception:
        has_xauth = False
    return {
        "platform": platform,
        "display": display or None,
        "has_display": bool(display),
        "has_xauth": has_xauth,
    }


def numbered(items: list[str]) -> list[str]:
    """Prepend 1./2./… so translated strings never contain numbers."""
    return [f"{index}. {item}" for index, item in enumerate(items, start=1)]


def build_howto_lines(tr: Callable[[str], str]) -> list[str]:
    """Numbered how-to steps (numbers added here, not in the strings)."""
    return numbered(
        [
            tr("x11setup.howto_step1"),
            tr("x11setup.howto_step2"),
            tr("x11setup.howto_step3"),
            tr("x11setup.howto_step4"),
        ]
    )


def build_local_lines(
    platform: str, state: dict, tr: Callable[[str], str]
) -> tuple[list[str], str | None]:
    """Return (body lines, technical details or None) for the local section."""
    if platform == "windows":
        lines, details = _windows_lines(state, tr)
    elif platform == "macos":
        lines, details = _macos_lines(state, tr)
    elif platform == "linux":
        lines, details = _linux_lines(state, tr)
    else:
        return [tr("x11setup.unknown_state")], None
    try:
        lines = [*lines, tr("x11setup.trusted_note")]
    except Exception:
        pass
    return lines, details


def _windows_lines(state: dict, tr: Callable[[str], str]) -> tuple[list[str], str | None]:
    if state.get("available"):
        lines = ["\u2713 " + tr("x11setup.windows_built_in")]
        source = str(state.get("source") or "").strip()
        if source:
            # Shown once, translated: never "Source: bundled (bundled)".
            shown = tr("x11setup.source_bundled") if "bundl" in source.lower() else tr("x11setup.source_installed")
            lines.append(tr("x11setup.source_label").format(source=shown))
        if state.get("running"):
            lines.append(tr("x11setup.display_running"))
        else:
            lines.append(tr("x11setup.display_not_running"))
        details = None
        last_error = str(state.get("last_error") or "").strip()
        if last_error:
            # Beginner sentence in the body; the raw technical text goes to
            # a smaller Details line so translations stay readable.
            lowered = last_error.lower()
            if "without the cookie" in lowered or "without asking" in lowered:
                try:
                    lines.append(tr("x11setup.auth_check_note"))
                except Exception:
                    lines.append(tr("x11setup.last_error_note"))
            else:
                lines.append(tr("x11setup.last_error_note"))
            details = tr("x11setup.details_label").format(error=last_error)
        return lines, details
    lines = ["\u2717 " + tr("x11setup.windows_missing_intro")]
    lines.extend(
        numbered(
            [
                tr("x11setup.windows_step1"),
                tr("x11setup.windows_step2"),
                tr("x11setup.windows_step3"),
                tr("x11setup.windows_step4"),
            ]
        )
    )
    lines.append(tr("x11setup.windows_auto_note"))
    lines.append(tr("x11setup.windows_firewall_note"))
    return lines, None


def _linux_lines(state: dict, tr: Callable[[str], str]) -> tuple[list[str], str | None]:
    has_display = bool(state.get("has_display"))
    has_xauth = bool(state.get("has_xauth"))
    if has_display and has_xauth:
        return ["\u2713 " + tr("x11setup.linux_display_ok")], None
    if not has_display:
        lines = ["\u2717 " + tr("x11setup.linux_no_display")]
        lines.extend(numbered([tr("x11setup.linux_step_desktop"), tr("x11setup.linux_step_reconnect")]))
        return lines, None
    lines = ["\u2717 " + tr("x11setup.linux_xauth_missing")]
    lines.extend(numbered([tr("x11setup.linux_step_xauth"), tr("x11setup.linux_step_reconnect")]))
    return lines, None


def _macos_lines(state: dict, tr: Callable[[str], str]) -> tuple[list[str], str | None]:
    has_display = bool(state.get("has_display"))
    has_xauth = bool(state.get("has_xauth"))
    if has_display and has_xauth:
        return ["\u2713 " + tr("x11setup.macos_ready")], None
    lines = ["\u2717 " + tr("x11setup.macos_missing_intro")]
    lines.extend(
        numbered(
            [
                tr("x11setup.macos_step1"),
                tr("x11setup.macos_step2"),
                tr("x11setup.macos_step3"),
            ]
        )
    )
    return lines, None


__all__ = [
    "build_howto_lines",
    "build_local_lines",
    "current_x11_platform",
    "describe_local_state",
    "download_url_for_platform",
    "numbered",
]
