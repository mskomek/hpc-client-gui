"""Static checks for the bundled VcXsrv Windows package (piece 4 fix round).

Text and AST checks only, with no network and no extraction, so they run on
Linux. The single behaviour test is Windows-only and uses a fake installer
that must fail verification; it never downloads anything.
"""

from __future__ import annotations

import ast
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = [pytest.mark.release, pytest.mark.license]

REPO_ROOT = Path(__file__).resolve().parents[1]
FETCH_SCRIPT = REPO_ROOT / "scripts" / "fetch_vcxsrv.ps1"
BUILD_RELEASE = REPO_ROOT / "scripts" / "build_release.ps1"
GUI_SPEC = REPO_ROOT / "build" / "windows" / "hpc-client-gui.spec"
CLI_SPEC = REPO_ROOT / "build" / "windows" / "hpc-client-cli.spec"
GITIGNORE = REPO_ROOT / ".gitignore"
NOTICES = REPO_ROOT / "THIRD_PARTY_NOTICES.md"
LICENCE_FILE = REPO_ROOT / "third_party_licenses" / "vcxsrv-GPL-3.0.txt"
COMPONENT_NOTICES = REPO_ROOT / "third_party_licenses" / "vcxsrv-components-NOTICES.txt"
BUILD_NOTICES = REPO_ROOT / "scripts" / "build_vcxsrv_notices.py"
SETUP_LINKS = REPO_ROOT / "src" / "hpc_gui" / "services" / "x11_setup_links.py"
LAUNCH = REPO_ROOT / "src" / "hpc_gui" / "services" / "embedded_xserver_launch.py"
PIN_MODULE = REPO_ROOT / "scripts" / "vcxsrv_pin.py"

PINNED_VERSION = "21.1.16.1"
PINNED_URL = (
    "https://github.com/marchaesen/vcxsrv/releases/download/21.1.16.1/"
    "vcxsrv-64.21.1.16.1.installer.exe"
)
PINNED_SIZE = "42993397"
PINNED_SHA256 = "DF7FED8F49665D0592528AB6BE9D07111EA73C6848283D128B77690E05B8F90B"
SOURCE_URL = "https://github.com/marchaesen/vcxsrv"
CACHED_NAME = "vcxsrv-64.21.1.16.1.installer.exe"

PRUNE_TOKENS = (
    "$PLUGINSDIR",
    "uninstall.exe",
    "plink.exe",
    "xlaunch.exe",
    "xcalc.exe",
    "xclock.exe",
    "libxml2-2.dll",
    "libiconv-2.dll",
    "libgcc_s_sjlj-1.dll",
    "libwinpthread-1.dll",
    "XCalc*",
    "XClock*",
)


def _load_pin():
    spec = importlib.util.spec_from_file_location("vcxsrv_pin", PIN_MODULE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["vcxsrv_pin"] = module
    spec.loader.exec_module(module)
    return module


def test_pin_module_exists_with_pinned_values():
    pin = _load_pin()
    assert pin.VERSION == PINNED_VERSION
    assert pin.URL == PINNED_URL
    assert str(pin.SIZE) == PINNED_SIZE
    assert pin.SHA256 == PINNED_SHA256
    assert pin.SOURCE_URL == SOURCE_URL


def test_fetch_script_pins_match_pin_module():
    pin = _load_pin()
    text = FETCH_SCRIPT.read_text(encoding="utf-8")
    assert PINNED_URL in text
    assert PINNED_SIZE in text
    assert PINNED_SHA256 in text
    assert PINNED_VERSION in text
    assert pin.VERSION in text
    version = re.search(r'\$VcxsrvVersion\s*=\s*"([^"]+)"', text)
    url = re.search(r'\$VcxsrvUrl\s*=\s*"([^"]+)"', text)
    size = re.search(r'\$VcxsrvSize\s*=\s*(\d+)', text)
    sha = re.search(r'\$VcxsrvSha256\s*=\s*"([^"]+)"', text)
    source = re.search(r'\$VcxsrvSourceUrl\s*=\s*"([^"]+)"', text)
    assert version and version.group(1) == pin.VERSION
    assert url and url.group(1) == pin.URL
    assert size and size.group(1) == str(pin.SIZE)
    assert sha and sha.group(1) == pin.SHA256
    assert source and source.group(1) == pin.SOURCE_URL


def test_fetch_script_verifies_before_extracting():
    text = FETCH_SCRIPT.read_text(encoding="utf-8")
    assert "Invoke-WebRequest" in text
    assert "UseBasicParsing" in text
    assert "Get-FileHash" in text
    hash_check = text.index("Get-FileHash")
    size_throw = text.index("size mismatch")
    hash_throw = text.index("SHA256 mismatch")
    extract_call = re.search(r"&\s*\$SevenZip", text)
    assert extract_call is not None, "7-Zip extraction call not found"
    assert hash_check < hash_throw < extract_call.start()
    assert size_throw < extract_call.start()


def test_fetch_script_single_verify_function_covers_both_paths():
    text = FETCH_SCRIPT.read_text(encoding="utf-8")
    definitions = list(re.finditer(r"function\s+([\w-]+)", text))
    assert definitions, "no function definition found in fetch script"
    verify_name: str | None = None
    for match in definitions:
        start = match.start()
        depth = 0
        body = text[start:]
        for i, char in enumerate(body):
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    body = body[: i + 1]
                    break
        if "size mismatch" in body and "SHA256 mismatch" in body and "Get-FileHash" in body:
            verify_name = match.group(1)
            break
    assert verify_name is not None, "no single verify function covers size + hash checks"
    calls = [m.start() for m in re.finditer(re.escape(verify_name), text)]
    # One definition plus at least two calls (explicit installer path and
    # cached/downloaded installer) before extraction.
    assert len(calls) >= 3, f"verify function {verify_name} must be called on every path"
    extract_call = re.search(r"&\s*\$SevenZip", text)
    assert extract_call is not None
    call_sites = [pos for pos in calls if pos != text.index(f"function {verify_name}")]
    assert len(call_sites) >= 2
    assert all(pos < extract_call.start() for pos in call_sites)
    assert "$InstallerPath" in text
    assert "Test-Path -LiteralPath $InstallerPath" in text or "Test-Path -LiteralPath $installerFile" in text


def test_fetch_script_has_no_trust_on_skip_shortcut():
    text = FETCH_SCRIPT.read_text(encoding="utf-8")
    assert "nothing to do" not in text
    assert ".download" in text
    assert CACHED_NAME in text


def test_fetch_script_offline_never_downloads():
    text = FETCH_SCRIPT.read_text(encoding="utf-8")
    assert "[switch]$Offline" in text or "[switch] $Offline" in text
    assert text.count("Invoke-WebRequest") == 1
    web_request = text.index("Invoke-WebRequest")
    offline_guards = [m.start() for m in re.finditer(r"\$Offline", text)]
    assert any(pos < web_request for pos in offline_guards), "-Offline must guard the download"
    assert "is not cached" in text
    assert "is invalid" in text


def test_fetch_script_download_is_robust():
    text = FETCH_SCRIPT.read_text(encoding="utf-8")
    assert '$ProgressPreference = "SilentlyContinue"' in text
    assert "-bor 3072" in text
    assert "-TimeoutSec" in text
    assert "Start-Sleep" in text


def test_fetch_script_extraction_uses_continue_and_assume_yes():
    text = FETCH_SCRIPT.read_text(encoding="utf-8")
    extract_call = re.search(r"&\s*\$SevenZip", text)
    assert extract_call is not None
    window = text[max(0, extract_call.start() - 600): extract_call.start()]
    assert '"Continue"' in window or "'Continue'" in window
    assert "-y" in text[extract_call.start(): extract_call.start() + 200]
    assert "exit code $sevenZipExitCode" in text or "exit code $" in text


def test_fetch_script_swaps_with_backup_and_rollback():
    text = FETCH_SCRIPT.read_text(encoding="utf-8")
    assert "vcxsrv.backup-" in text
    assert "vcxsrv.staging-*" in text
    assert "Close the app or VcXsrv and retry" in text
    staging_sweep = text.index("vcxsrv.staging-*")
    try_pos = text.index("try {")
    assert staging_sweep > try_pos, "stale staging/backup sweep must be inside the try"


def test_fetch_script_prunes_unneeded_files():
    text = FETCH_SCRIPT.read_text(encoding="utf-8")
    for token in PRUNE_TOKENS:
        assert token in text, f"prune token missing: {token}"
    assert "VCXSRV_VERSION.txt" in text
    assert "a subset" in text


def test_fetch_script_requires_7zip_with_install_hint():
    text = FETCH_SCRIPT.read_text(encoding="utf-8")
    assert "7z.exe" in text
    assert "7zip.7zip" in text


def test_build_release_fetches_before_gui_build():
    text = BUILD_RELEASE.read_text(encoding="utf-8")
    fetch_at = text.index("fetch_vcxsrv.ps1")
    gui_at = text.index("hpc-client-gui.spec")
    assert fetch_at < gui_at
    exe_path = "third_party/vcxsrv/vcxsrv.exe"
    assert exe_path in text.replace("\\", "/")


def test_build_release_throws_when_exe_missing_and_sets_require_flag():
    text = BUILD_RELEASE.read_text(encoding="utf-8")
    assert "VcXsrv bundle missing after fetch" in text
    assert "throw" in text
    assert "HPC_REQUIRE_VCXSRV" in text
    assert '$env:HPC_REQUIRE_VCXSRV = "1"' in text
    assert "Remove-Item Env:HPC_REQUIRE_VCXSRV" in text


def test_build_release_passes_offline_through():
    text = BUILD_RELEASE.read_text(encoding="utf-8")
    assert "-Offline" in text
    fetch_line = next(
        line for line in text.splitlines() if "fetch_vcxsrv.ps1" in line or "vcxsrvArguments" in line
    )
    assert fetch_line is not None
    assert re.search(r"if\s*\(\$Offline\)", text) is not None


def test_gui_spec_bundles_vcxsrv_folder_exact_dest():
    text = GUI_SPEC.read_text(encoding="utf-8")
    assert "third_party/vcxsrv" in text
    tree = ast.parse(text, filename=str(GUI_SPEC))
    dests: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "append":
            for arg in node.args:
                if isinstance(arg, ast.Tuple) and len(arg.elts) == 2:
                    dest = arg.elts[1]
                    if isinstance(dest, ast.Constant) and isinstance(dest.value, str):
                        dests.append(dest.value)
    assert "third_party/vcxsrv" in dests, f"exact datas dest missing: {dests}"
    excluded: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        if len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
            continue
        if node.targets[0].id != "EXCLUDED_NAME_PATTERNS":
            continue
        excluded = [elt.value for elt in ast.walk(node) if isinstance(elt, ast.Constant) and isinstance(elt.value, str)]
    assert excluded, "EXCLUDED_NAME_PATTERNS not found in GUI spec"
    bundled_name = "third_party/vcxsrv/vcxsrv.exe"
    assert not any(pattern in bundled_name for pattern in excluded)


def test_gui_spec_require_flag_matches_bundled_candidates():
    spec_text = GUI_SPEC.read_text(encoding="utf-8")
    assert "HPC_REQUIRE_VCXSRV" in spec_text
    assert "SystemExit" in spec_text
    assert "[spec] warning:" in spec_text
    assert "no embedded X server" in spec_text
    launch_text = LAUNCH.read_text(encoding="utf-8")
    assert '"third_party"' in launch_text
    assert '"vcxsrv"' in launch_text
    assert '"vcxsrv.exe"' in launch_text


def test_cli_spec_does_not_bundle_vcxsrv():
    text = CLI_SPEC.read_text(encoding="utf-8")
    ast.parse(text, filename=str(CLI_SPEC))
    assert "vcxsrv" not in text.lower()


def test_gitignore_ignores_bundle():
    lines = GITIGNORE.read_text(encoding="utf-8").splitlines()
    assert "/third_party/vcxsrv/" in [line.strip() for line in lines]


def test_notices_cover_vcxsrv_subset():
    text = NOTICES.read_text(encoding="utf-8")
    assert "VcXsrv" in text
    assert "GPL-3.0" in text
    assert SOURCE_URL in text
    assert PINNED_SHA256 in text
    assert "third_party_licenses/vcxsrv-GPL-3.0.txt" in text
    assert "third_party_licenses/vcxsrv-components-NOTICES.txt" in text
    assert "a subset" in text
    assert "unmodified upstream binaries (a subset" in text
    head = LICENCE_FILE.read_text(encoding="utf-8")[:600]
    assert "GNU GENERAL PUBLIC LICENSE" in head
    assert "Version 3, 29 June 2007" in head


def test_vcxsrv_component_notices_bundle():
    assert BUILD_NOTICES.is_file(), "scripts/build_vcxsrv_notices.py missing"
    assert COMPONENT_NOTICES.is_file(), "vcxsrv-components-NOTICES.txt missing"
    text = COMPONENT_NOTICES.read_text(encoding="utf-8")
    assert text.startswith("VcXsrv bundled component notices")
    assert "b1c7712a2584b263f44fa24e8c493f4f59c472ea" in text
    for section in (
        "X.Org X server",
        "Mesa",
        "FreeType",
        "OpenSSL",
        "zlib",
        "libX11",
        "libxcb",
        "libXau",
    ):
        assert section in text, f"component section missing: {section}"


def test_setup_links_divergence_is_explicit():
    """x11_setup_links.py intentionally points at the releases page, not the
    pinned installer: the fetch script is the only source of pinned bytes."""
    links_text = SETUP_LINKS.read_text(encoding="utf-8")
    fetch_text = FETCH_SCRIPT.read_text(encoding="utf-8")
    assert "releases/latest" in links_text
    assert PINNED_URL not in links_text
    assert PINNED_URL in fetch_text


@pytest.mark.skipif(os.name != "nt", reason="requires Windows PowerShell")
def test_fetch_script_rejects_unverified_installer_offline(tmp_path):
    cache = tmp_path / "cache"
    cache.mkdir()
    dest = tmp_path / "dest"
    fake = tmp_path / "fake-installer.exe"
    fake.write_bytes(b"not the real installer")
    first = subprocess.run(
        [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(FETCH_SCRIPT),
            "-InstallerPath", str(fake),
            "-Destination", str(dest),
            "-CacheDir", str(cache),
            "-Offline",
        ],
        capture_output=True, text=True, timeout=120,
    )
    assert first.returncode != 0
    assert not dest.exists()
    assert fake.is_file()

    empty_cache = tmp_path / "empty-cache"
    empty_cache.mkdir()
    dest2 = tmp_path / "dest2"
    second = subprocess.run(
        [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(FETCH_SCRIPT),
            "-Destination", str(dest2),
            "-CacheDir", str(empty_cache),
            "-Offline",
        ],
        capture_output=True, text=True, timeout=120,
    )
    assert second.returncode != 0
    assert not dest2.exists()
