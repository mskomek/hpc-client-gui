"""Literal first-party import_module() targets must ship in every GUI package.

PyInstaller cannot see modules loaded only through importlib.import_module(),
so each literal ``hpc_gui.*`` target has to be listed in the GUI specs'
hiddenimports and exercised by the packaged smoke import surfaces.
"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "hpc_gui"
GUI_SPECS = (
    ROOT / "build" / "windows" / "hpc-client-gui.spec",
    ROOT / "build" / "linux" / "hpc-client-gui-linux.spec",
    ROOT / "build" / "macos" / "hpc-client-gui.spec",
)


def _is_import_module_call(node: ast.Call) -> bool:
    func = node.func
    if isinstance(func, ast.Name):
        return func.id == "import_module"
    return isinstance(func, ast.Attribute) and func.attr == "import_module"


def _literal_first_party_targets() -> set[str]:
    targets: set[str] = set()
    for path in SRC.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and _is_import_module_call(node) and node.args):
                continue
            arg = node.args[0]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.startswith("hpc_gui."):
                targets.add(arg.value)
    return targets


def _spec_hiddenimports(spec: Path) -> set[str]:
    tree = ast.parse(spec.read_text(encoding="utf-8"), filename=str(spec))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "hiddenimports" for target in node.targets
        ):
            names.update(
                sub.value for sub in ast.walk(node.value)
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str)
            )
    return names


def test_parser_registry_dynamic_target_is_detected():
    assert "hpc_gui.services.parsers" in _literal_first_party_targets()


def test_literal_dynamic_imports_are_gui_spec_hiddenimports():
    targets = _literal_first_party_targets()
    for spec in GUI_SPECS:
        missing = sorted(targets - _spec_hiddenimports(spec))
        assert not missing, f"{spec.relative_to(ROOT)} lacks hiddenimports {missing}"


def test_literal_dynamic_imports_are_packaged_smoke_surfaces():
    from hpc_gui.wx_shell_smoke_contract import _PACKAGED_SMOKE_SURFACES

    surfaced = {module for modules in _PACKAGED_SMOKE_SURFACES.values() for module in modules}
    missing = sorted(_literal_first_party_targets() - surfaced)
    assert not missing, f"packaged smoke never imports {missing}"
