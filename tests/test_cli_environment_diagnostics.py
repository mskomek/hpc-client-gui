from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from hpc_gui.cli.environment_diagnostics import (
    TERMINAL_ASSETS,
    runtime_environment_diagnostics,
)


pytestmark = pytest.mark.unit


def test_linux_diagnostics_require_the_explicit_webkit_backend(tmp_path: Path):
    calls = []
    backend = object()
    html2 = SimpleNamespace(
        WebViewBackendWebKit=backend,
        WebView=SimpleNamespace(
            IsBackendAvailable=lambda selected: calls.append(selected) or selected is backend
        ),
    )
    for name in TERMINAL_ASSETS:
        (tmp_path / name).write_bytes(b"asset")

    result = runtime_environment_diagnostics(
        platform_name="linux",
        wx_module=SimpleNamespace(version=lambda: "4.2.1 gtk3"),
        wx_html2_module=html2,
        assets_root=tmp_path,
    )

    assert calls == [backend]
    assert result["wx_version"] == "4.2.1 gtk3"
    assert result["wx_webview_backend"] == "webkit"
    assert result["wx_webview_available"] is True
    assert result["terminal_assets_missing"] == []


def test_linux_diagnostics_fail_closed_without_webkit_or_terminal_assets(tmp_path: Path):
    html2 = SimpleNamespace(
        WebView=SimpleNamespace(IsBackendAvailable=lambda _backend: True),
        WebViewBackendDefault="default",
    )

    result = runtime_environment_diagnostics(
        platform_name="linux",
        wx_module=SimpleNamespace(version=lambda: "test"),
        wx_html2_module=html2,
        assets_root=tmp_path,
    )

    assert result["wx_webview_backend"] == "webkit-unavailable"
    assert result["wx_webview_available"] is False
    assert result["terminal_assets_missing"] == list(TERMINAL_ASSETS)
