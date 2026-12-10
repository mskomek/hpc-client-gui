"""Download-page URLs for the X11 setup guide.

Single source of truth; the guide dialog and its tests import from here so
the links cannot drift between languages.
"""

from __future__ import annotations

VCXSRV_RELEASES_URL = "https://github.com/marchaesen/vcxsrv/releases/latest"
XQUARTZ_URL = "https://www.xquartz.org/"

__all__ = ["VCXSRV_RELEASES_URL", "XQUARTZ_URL"]
