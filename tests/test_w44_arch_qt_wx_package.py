"""W44 — ARCH-QT-WX / ARCH-PACKAGE pins (evidence reconciliation wave).

Owned requirements:
- HPC-W10-TODO-ARCH-QT-WX-001: no new Qt-only service logic while wx is target.
- HPC-W10-TODO-ARCH-QT-WX-002: wx runtime must not import Qt UI modules
  (``hpc_gui.ui.*``); shared values live in framework-neutral modules.
- HPC-W10-TODO-ARCH-PACKAGE-001: PyInstaller hidden imports re-audited;
  V2 ships wx and excludes the retired Qt runtime.

These tests pin the W44 correction; they do not weaken any other suite.
"""

from __future__ import annotations

import pathlib
import re
import subprocess
import sys

import pytest

pytestmark = [pytest.mark.unit, pytest.mark.contract, pytest.mark.regression]

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SERVICES = SRC / "hpc_gui" / "services"

EXPECTED_PLUGIN_REQUEST_URL = (
    "https://github.com/mskomek/hpc-client-gui-plugins/issues/new"
    "?template=plugin-request.yml"
)

_UI_IMPORT_RE = re.compile(r"^\s*(?:from|import)\s+hpc_gui\.ui\b", re.MULTILINE)
_QT_IMPORT_RE = re.compile(r"^\s*(?:from|import)\s+(?:PySide6|PyQt[56])\b", re.MULTILINE)

NEUTRAL_MODULES = [
    SERVICES / "remote_entry_format.py",
    SERVICES / "plugin_request.py",
]

WX_CONSUMERS = [
    SRC / "hpc_gui" / "wx_local_files.py",
    SRC / "hpc_gui" / "wx_remote_files_view.py",
    SRC / "hpc_gui" / "wx_shell.py",
]


def test_w44_neutral_modules_are_qt_free_and_ui_free():
    """ARCH-QT-WX-001/002: new shared modules import neither Qt nor hpc_gui.ui."""
    for path in NEUTRAL_MODULES:
        assert path.is_file(), f"missing neutral module {path}"
        src = path.read_text(encoding="utf-8")
        assert _QT_IMPORT_RE.search(src) is None, f"{path.name} imports Qt"
        assert _UI_IMPORT_RE.search(src) is None, f"{path.name} imports hpc_gui.ui"


def test_w44_wx_runtime_has_no_hpc_gui_ui_imports():
    """ARCH-QT-WX-002: wx consumers must not import hpc_gui.ui.* for shared behavior."""
    offenders = []
    for path in WX_CONSUMERS:
        src = path.read_text(encoding="utf-8")
        if _UI_IMPORT_RE.search(src):
            offenders.append(path.name)
    assert not offenders, f"wx modules still import hpc_gui.ui.*: {offenders}"


def test_w44_plugin_request_url_single_sourced():
    """ARCH-QT-WX-002: plugin-request URL lives in the neutral module."""
    from hpc_gui.services.plugin_request import (
        PLUGIN_REQUEST_URL,
        is_allowed_plugin_request_url,
    )

    assert PLUGIN_REQUEST_URL == EXPECTED_PLUGIN_REQUEST_URL
    assert is_allowed_plugin_request_url(EXPECTED_PLUGIN_REQUEST_URL) is True
    assert is_allowed_plugin_request_url("https://evil.example.com/x") is False
    # The active wx request button must use the canonical URL and validator.
    view_src = (SRC / "hpc_gui" / "_wx_plugins_management.py").read_text(encoding="utf-8")
    assert "from hpc_gui.services.plugin_request import PLUGIN_REQUEST_URL, is_allowed_plugin_request_url" in view_src
    assert "is_allowed_plugin_request_url(PLUGIN_REQUEST_URL)" in view_src
    assert "wx.LaunchDefaultBrowser(PLUGIN_REQUEST_URL)" in view_src
    assert "PLUGIN_REQUEST_URL = (" not in view_src


def test_w44_entry_format_consumers_share_neutral_service():
    """ARCH-QT-WX-002: all remaining directory consumers use the neutral implementation."""
    from hpc_gui.services import remote_entry_format as neutral

    consumers = (
        ROOT / "legacy_qt" / "hpc_gui" / "ui" / "widgets" / "_remote_tree.py",
        ROOT / "legacy_qt" / "hpc_gui" / "ui" / "widgets" / "_remote_tree_view.py",
        SRC / "hpc_gui" / "wx_remote_files_listing.py",
    )
    for consumer in consumers:
        assert consumer.is_file(), f"directory consumer missing: {consumer}"
        assert "hpc_gui.services.remote_entry_format" in consumer.read_text(encoding="utf-8")
    assert neutral.fmt_size(1536) == "1.5 KB"
    assert neutral.natural_sort_key("file10") > neutral.natural_sort_key("file2")


def test_w44_wx_imports_without_qt_ui_or_pyside():
    """ARCH-QT-WX-002 runtime proof: wx consumers load with no hpc_gui.ui/PySide6."""
    code = (
        "import sys; "
        "sys.path.insert(0, 'src'); "
        "import hpc_gui.wx_local_files as w1, hpc_gui.wx_remote_files_view as w2; "
        "from hpc_gui.services.plugin_request import PLUGIN_REQUEST_URL as u; "
        "ui = sorted(m for m in sys.modules if m == 'hpc_gui.ui' or m.startswith('hpc_gui.ui.')); "
        "qt = sorted(m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')); "
        "print('UI_MODULES:', ui); print('QT_MODULES:', qt); print('URL:', u); "
        "assert not ui, ui; assert not qt, qt"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert proc.returncode == 0, f"wx ui-free import failed:\n{proc.stdout}\n{proc.stderr}"
    assert f"URL: {EXPECTED_PLUGIN_REQUEST_URL}" in proc.stdout


def test_w44_package_hidden_imports_are_intentional():
    """V2 ships the wx runtime and excludes legacy Qt from production bundles."""
    spec = ROOT / "build" / "windows" / "hpc-client-gui.spec"
    assert spec.is_file(), "windows PyInstaller spec missing"
    text = spec.read_text(encoding="utf-8")
    hidden_imports = text.split("hiddenimports =", 1)[1].split("binaries =", 1)[0]
    excludes = text.split("excludes =", 1)[1].split("# Files that must never ship", 1)[0]
    assert "PySide6" not in hidden_imports, "legacy Qt must not be bundled in V2"
    assert '"PySide6"' in excludes and '"shiboken6"' in excludes
    decision = (ROOT / "docs" / "decisions" / "V2_RUNTIME_DECISION.md").read_text(encoding="utf-8")
    assert "wx" in decision.lower() and "pyside6" in decision.lower()
