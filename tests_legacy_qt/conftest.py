"""Load preserved Qt modules and share the repository's offline fixtures."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT / "src", ROOT / "tests"):
    value = str(candidate)
    if value not in sys.path:
        sys.path.insert(0, value)

import hpc_gui  # noqa: E402

LEGACY_PACKAGE_ROOT = str(ROOT / "legacy_qt" / "hpc_gui")
if LEGACY_PACKAGE_ROOT not in hpc_gui.__path__:
    hpc_gui.__path__.append(LEGACY_PACKAGE_ROOT)

_SHARED_FIXTURES_NAME = "hpc_gui_default_test_fixtures"
_SHARED_FIXTURES_PATH = ROOT / "tests" / "conftest.py"
_SPEC = importlib.util.spec_from_file_location(_SHARED_FIXTURES_NAME, _SHARED_FIXTURES_PATH)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError(f"Cannot load shared test fixtures: {_SHARED_FIXTURES_PATH}")
_MODULE = importlib.util.module_from_spec(_SPEC)
sys.modules[_SHARED_FIXTURES_NAME] = _MODULE
_SPEC.loader.exec_module(_MODULE)
pytest_plugins = (_SHARED_FIXTURES_NAME,)
