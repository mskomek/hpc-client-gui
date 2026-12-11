"""Give each WebView test subprocess its own WebView2 user-data folder.

A test child that ends with ``os._exit`` can leave its ``msedgewebview2.exe``
processes holding the shared user-data folder for a moment. The next child
that opens the same folder then fails controller creation with E_ABORT
(0x80004004) on Windows. A private folder per child removes that coupling.
The variable is ignored by the GTK/WebKit and macOS backends.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

_PROFILE_ROOT = Path(__file__).resolve().parents[2] / ".tmp" / "webview2-test-profiles"


def run_isolated_webview2(command, *, env=None, **kwargs):
    """``subprocess.run`` with a fresh WEBVIEW2_USER_DATA_FOLDER for the child."""
    child_env = dict(os.environ if env is None else env)
    _PROFILE_ROOT.mkdir(parents=True, exist_ok=True)
    profile = tempfile.mkdtemp(prefix="wv2-", dir=_PROFILE_ROOT)
    child_env["WEBVIEW2_USER_DATA_FOLDER"] = profile
    try:
        return subprocess.run(command, env=child_env, **kwargs)
    finally:
        shutil.rmtree(profile, ignore_errors=True)


__all__ = ["run_isolated_webview2"]
