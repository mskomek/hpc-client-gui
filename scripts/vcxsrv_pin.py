"""Pinned VcXsrv upstream for the Windows package (single source of truth).

The PowerShell fetch script (scripts/fetch_vcxsrv.ps1) carries the same
constants; tests/test_vcxsrv_packaging.py checks they stay equal.
"""

from __future__ import annotations

VERSION = "21.1.16.1"
URL = "https://github.com/marchaesen/vcxsrv/releases/download/21.1.16.1/vcxsrv-64.21.1.16.1.installer.exe"
SIZE = 42993397
SHA256 = "DF7FED8F49665D0592528AB6BE9D07111EA73C6848283D128B77690E05B8F90B"
SOURCE_URL = "https://github.com/marchaesen/vcxsrv"
SOURCE_TAG = "21.1.16.1"
SOURCEFORGE_URL = "https://sourceforge.net/projects/vcxsrv/"
