# -*- mode: python ; coding: utf-8 -*-
# build/windows/hpc-client-gui.spec

from __future__ import annotations
import os
from pathlib import Path

import wx

# PyInstaller provides SPECPATH in spec execution namespace.
SPEC_PATH = Path(globals().get("SPECPATH", "")).resolve()
if not SPEC_PATH.is_file():
    SPEC_PATH = (Path.cwd() / "build" / "windows" / "hpc-client-gui.spec").resolve()

SPEC_DIR = SPEC_PATH.parent  # .../<repo>/build/windows

# Find repo root by walking upwards until "src" folder exists
REPO_ROOT = SPEC_DIR
while REPO_ROOT != REPO_ROOT.parent and not (REPO_ROOT / "src").is_dir():
    REPO_ROOT = REPO_ROOT.parent
if not (REPO_ROOT / "src").is_dir():
    raise SystemExit(f"[spec] Could not locate repo root from {SPEC_DIR}")

SRC_DIR = REPO_ROOT / "src"
ENTRY_SCRIPT = SRC_DIR / "hpc_gui" / "__main__.py"

ASSETS_DIR = SRC_DIR / "hpc_gui" / "assets"
I18N_DIR   = SRC_DIR / "hpc_gui" / "i18n"
DOCS_DIR   = SRC_DIR / "hpc_gui" / "docs"

ICON_PATH = SPEC_DIR / "hpc-client-gui.ico"
VERSION_FILE = SPEC_DIR / "version_info.txt"

# -----------------------------
# Build toggles
# -----------------------------
ONEFILE = False          # <<< TEK DOSYA İÇİN TRUE
ENABLE_UPX = False      # Kurumsal ortam için False önerilir

if not ENTRY_SCRIPT.exists():
    raise SystemExit(f"[spec] ENTRY_SCRIPT not found: {ENTRY_SCRIPT}")

block_cipher = None

datas = []
if ASSETS_DIR.exists():
    datas.append((str(ASSETS_DIR), "hpc_gui/assets"))
if ICON_PATH.exists():
    # Keep the same icon available at runtime for the window/taskbar in releases.
    datas.append((str(ICON_PATH), "hpc_gui/assets"))
if I18N_DIR.exists():
    datas.append((str(I18N_DIR), "hpc_gui/i18n"))
if DOCS_DIR.exists():
    datas.append((str(DOCS_DIR), "hpc_gui/docs"))
for _license_name in ("LICENSE", "COMMERCIAL_LICENSE.md", "THIRD_PARTY_NOTICES.md", "QT_LGPL_SOURCE_OFFER.md", "THIRD_PARTY_VERSIONS.txt", "SBOM.cdx.json", "QT_LGPL_SOURCES.json"):
    _license_path = REPO_ROOT / _license_name
    if _license_path.exists():
        datas.append((str(_license_path), "."))
THIRD_PARTY_LICENSES_DIR = REPO_ROOT / "third_party_licenses"
if THIRD_PARTY_LICENSES_DIR.exists():
    datas.append((str(THIRD_PARTY_LICENSES_DIR), "third_party_licenses"))
VCXSRV_DIR = REPO_ROOT / "third_party" / "vcxsrv"
VCXSRV_EXE = VCXSRV_DIR / "vcxsrv.exe"
if VCXSRV_EXE.is_file():
    # The frozen app looks this up as <_MEIPASS>/third_party/vcxsrv/vcxsrv.exe
    # (see services/embedded_xserver_launch._bundled_candidates). The name
    # below matches none of EXCLUDED_NAME_PATTERNS, so _keep_entry keeps it.
    datas.append((str(VCXSRV_DIR), "third_party/vcxsrv"))
elif os.environ.get("HPC_REQUIRE_VCXSRV") == "1":
    raise SystemExit(
        "[spec] VcXsrv bundle missing: third_party/vcxsrv/vcxsrv.exe not found. "
        "Run scripts/fetch_vcxsrv.ps1 before the release GUI build."
    )
else:
    print("[spec] warning: this build has no embedded X server (third_party/vcxsrv/vcxsrv.exe not found).")

PUTTY_DIR = REPO_ROOT / "third_party" / "putty"
PLINK_EXE = PUTTY_DIR / "plink.exe"
if PLINK_EXE.is_file():
    datas.append((str(PUTTY_DIR), "third_party/putty"))
elif os.environ.get("HPC_REQUIRE_PLINK") == "1":
    raise SystemExit(
        "[spec] PuTTY plink bundle missing: third_party/putty/plink.exe not found. "
        "Run scripts/fetch_plink.ps1 before the release GUI build."
    )
else:
    print("[spec] warning: this build has no bundled PuTTY plink.exe.")

# W56 RUNTIME-DEPENDENCY-001 re-audit (V2 runtime decision
# docs/decisions/V2_RUNTIME_DECISION.md): wx is the V2 production runtime and
# Qt/PySide6 is legacy-only, not shipped in the V2 production package. The
# PySide6/QtWebEngine hidden imports are therefore removed from the
# production bundle; Qt remains reachable only via the unadvertised
# `legacy-qt` extra in source checkouts, never from the packaged app.
hiddenimports = sorted(
    {
        "hpc_gui.cli",
        "hpc_gui.cli.main",
        "hpc_gui.cli.session",
        "hpc_gui.cli.files",
        # Loaded only via import_module() in services/parser_registry.py.
        "hpc_gui.services.parsers",
    }
)

binaries = []
_webview2_loader = Path(wx.__file__).resolve().parent / "WebView2Loader.dll"
if _webview2_loader.is_file():
    # wxWidgets loads this DLL by bare name; keep it beside the PyInstaller DLL set.
    binaries.append((str(_webview2_loader), "."))

excludes = [
    "_hpc_gui_perf_probe",
    # W56 RUNTIME-DEPENDENCY-001: Qt is legacy-only, never shipped in the V2
    # production bundle. PyInstaller follows the source-only Qt fallback import
    # branch statically, so it must be excluded explicitly (CLI spec already does).
    "PySide6",
    "shiboken6",
]

# Files that must never ship in production bundles. DevTools resources
# (72 MiB debug pak + 11 MiB standard pak) exist for browser debugging only;
# the terminal WebView never loads them. Per the V2 runtime decision
# (W56 RUNTIME-DEPENDENCY-001), QtWebEngine/Qt binaries must not ship in the
# V2 production bundle: the wx terminal uses WebView2, not QtWebEngine.
EXCLUDED_NAME_PATTERNS = (
    "qtwebengine_devtools_resources",
)


def _keep_entry(entry) -> bool:
    name = str(entry[0]).replace("\\", "/").lower()
    return not any(pattern in name for pattern in EXCLUDED_NAME_PATTERNS)


def _report_savings(stage: str, entries) -> None:
    print(f"[spec] {stage}: excluded {len(entries)} devtool/unused entries")


a = Analysis(
    [str(ENTRY_SCRIPT)],
    pathex=[str(REPO_ROOT), str(SRC_DIR)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

_excluded = [entry for entry in a.datas + a.binaries if not _keep_entry(entry)]
a.datas = [entry for entry in a.datas if _keep_entry(entry)]
a.binaries = [entry for entry in a.binaries if _keep_entry(entry)]
_report_savings("post-analysis", _excluded)

# VcXsrv's DLLs (for example swrast_dri.dll) import from vcxsrv.exe, so
# PyInstaller's dependency analysis copies a second vcxsrv.exe to the top of
# _internal. The real one lives in third_party/vcxsrv with its data files;
# drop the stray top-level copy.
_stray_vcxsrv = [entry for entry in a.binaries if entry[0].replace("\\", "/").lower() == "vcxsrv.exe"]
a.binaries = [entry for entry in a.binaries if entry not in _stray_vcxsrv]
if _stray_vcxsrv:
    print("[spec] dropped stray top-level vcxsrv.exe collected by dependency analysis")

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

if ONEFILE:
    # -----------------------------
    # ONEFILE: tek exe
    # -----------------------------
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.zipfiles,
        a.datas,
        [],
        name="hpc-client-gui",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=ENABLE_UPX,
        upx_exclude=[],
        console=False,
        icon=str(ICON_PATH) if ICON_PATH.exists() else None,
        version=str(VERSION_FILE) if VERSION_FILE.exists() else None,
    )
else:
    # -----------------------------
    # ONEDIR: klasörlü dağıtım
    # -----------------------------
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="hpc-client-gui",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=ENABLE_UPX,
        upx_exclude=[],
        console=False,
        icon=str(ICON_PATH) if ICON_PATH.exists() else None,
        version=str(VERSION_FILE) if VERSION_FILE.exists() else None,
    )

    coll = COLLECT(
        exe,
        a.binaries,
        a.zipfiles,
        a.datas,
        strip=False,
        upx=ENABLE_UPX,
        upx_exclude=[],
        name="hpc-client-gui",
    )
