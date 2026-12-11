"""`python -m hpc_gui <command>` must reach the CLI for every command."""
from __future__ import annotations

import ast
from pathlib import Path

from hpc_gui.cli._contracts import ROOT_ALIASES
from hpc_gui.cli.main import _parser

MAIN = Path(__file__).resolve().parents[1] / "src" / "hpc_gui" / "__main__.py"


def _routed_commands() -> set[str]:
    tree = ast.parse(MAIN.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "_CLI_COMMANDS" for t in node.targets):
            return set(ast.literal_eval(node.value))
    raise AssertionError("_CLI_COMMANDS not found")


def _top_level_groups() -> set[str]:
    parser = _parser()
    action = next(a for a in parser._actions if a.dest == "group")
    return set(action.choices)


def test_every_cli_group_and_alias_routes_to_the_cli():
    routed = _routed_commands()
    missing = (_top_level_groups() | set(ROOT_ALIASES)) - routed
    assert not missing, f"these commands would start the GUI instead: {sorted(missing)}"


def test_sh_invocation_is_routed_to_the_cli():
    routed = _routed_commands()
    argv = ["--profile", "arf", "sh", "scontrol show job 1"]
    assert any(argument in routed for argument in argv)
