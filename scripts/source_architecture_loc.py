"""First-party source inventory and physical-line limit gate."""

from __future__ import annotations

import subprocess
from pathlib import Path

LIMIT = 500
SOURCE_GLOBS = ("*.py", "*.js", "*.ps1", "*.sh")
EXCLUDED_PARTS = {".git", ".tmp", ".venv", "venv", "__pycache__"}
VENDOR_EXCLUSIONS = {
    "src/hpc_gui/assets/terminal/xterm.js": "Vendored @xterm/xterm; documented in NOTICE.md",
    "src/hpc_gui/assets/terminal/addon-fit.js": "Vendored @xterm/addon-fit; documented in NOTICE.md",
}


def _git_paths(root: Path, *arguments: str) -> set[str]:
    output = subprocess.run(
        ["git", *arguments, "-z", "--", *SOURCE_GLOBS],
        cwd=root,
        check=True,
        stdout=subprocess.PIPE,
    ).stdout
    return {item.decode("utf-8") for item in output.split(b"\0") if item}


def _included(path: str) -> bool:
    parts = Path(path).parts
    return (
        Path(path).suffix in {".py", ".js", ".ps1", ".sh"}
        and not EXCLUDED_PARTS.intersection(parts)
        and path.replace("\\", "/") not in VENDOR_EXCLUSIONS
    )


def _inventory(root: Path) -> dict[str, dict[str, int]]:
    paths = _git_paths(root, "ls-files", "--cached")
    paths.update(_git_paths(root, "ls-files", "--others", "--exclude-standard"))
    inventory: dict[str, dict[str, int]] = {}
    for relative in sorted(path for path in paths if _included(path)):
        target = root / relative
        if target.is_file():
            source = target.read_bytes().decode("utf-8", errors="replace")
            inventory[relative.replace("\\", "/")] = {"loc": len(source.splitlines())}
    return inventory


def _changed_paths(root: Path, base: str) -> set[str]:
    changed: set[str] = set()
    commands = (
        ("diff", "--name-only", "--diff-filter=ACMR", base, "HEAD"),
        ("diff", "--name-only", "--diff-filter=ACMR"),
        ("diff", "--cached", "--name-only", "--diff-filter=ACMR"),
    )
    for arguments in commands:
        output = subprocess.run(
            ["git", *arguments, "--", *SOURCE_GLOBS],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        changed.update(output.splitlines())
    changed.update(_git_paths(root, "ls-files", "--others", "--exclude-standard"))
    return changed


def run_local_loc_gate(root: Path, scope: str, base: str) -> dict[str, object]:
    """Count tracked and local first-party sources across supported languages."""
    inventory = _inventory(root)
    selected = sorted(inventory)
    if scope != "project":
        selected = sorted(set(_changed_paths(root, base)) & inventory.keys())
    errors = [
        f"{path}: {inventory[path]['loc']} physical lines exceeds {LIMIT}"
        for path in selected
        if inventory[path]["loc"] > LIMIT
    ]
    return {
        "status": "FAIL" if errors else "PASS",
        "scope": scope,
        "source_count": len(selected),
        "source_inventory_count": len(inventory),
        "over_limit_source_count": sum(item["loc"] > LIMIT for item in inventory.values()),
        "errors": errors,
        "exit_code": 1 if errors else 0,
    }
