"""Runtime diagnostics used by the local ``doctor environment`` command."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

TERMINAL_ASSETS = (
    "wx_index.html",
    "wx_bridge.js",
    "xterm.js",
    "xterm.css",
    "addon-fit.js",
)


def _terminal_asset_root() -> Path:
    return Path(__file__).resolve().parents[1] / "assets" / "terminal"


def _webview_status(html2: Any, platform_name: str) -> tuple[str, bool]:
    webview = getattr(html2, "WebView", None)
    is_available = getattr(webview, "IsBackendAvailable", None)
    if not callable(is_available):
        return "unknown", False
    if platform_name == "linux":
        backend = getattr(html2, "WebViewBackendWebKit", None)
        if backend is None:
            return "webkit-unavailable", False
        try:
            return "webkit", bool(is_available(backend))
        except Exception:
            return "webkit", False
    backend = getattr(html2, "WebViewBackendDefault", None)
    try:
        return "platform-default", bool(is_available(backend))
    except Exception:
        return "platform-default", False


def _loaded_qt_modules() -> list[str]:
    roots = ("PySide", "PyQt", "shiboken")
    return sorted({name.split(".", 1)[0] for name in sys.modules
                   if name.startswith(roots)})


def runtime_environment_diagnostics(
    *,
    platform_name: str | None = None,
    wx_module: Any | None = None,
    wx_html2_module: Any | None = None,
    assets_root: Path | None = None,
) -> dict[str, Any]:
    """Report WebView, terminal asset, and Qt runtime facts without GUI startup."""
    platform_name = platform_name or sys.platform
    if wx_module is None or wx_html2_module is None:
        try:
            import wx
            import wx.html2
        except Exception:
            wx_module = None
            wx_html2_module = None
        else:
            wx_module = wx
            wx_html2_module = wx.html2

    if wx_module is None or wx_html2_module is None:
        wx_version = "unavailable"
        backend_name, backend_available = "unavailable", False
    else:
        try:
            wx_version = str(wx_module.version())
        except Exception:
            wx_version = "unknown"
        backend_name, backend_available = _webview_status(wx_html2_module, platform_name)

    asset_root = assets_root or _terminal_asset_root()
    missing_assets = [name for name in TERMINAL_ASSETS
                      if not (asset_root / name).is_file()]
    return {
        "wx_version": wx_version,
        "wx_webview_backend": backend_name,
        "wx_webview_available": backend_available,
        "terminal_assets_missing": missing_assets,
        "qt_modules_loaded": _loaded_qt_modules(),
    }
