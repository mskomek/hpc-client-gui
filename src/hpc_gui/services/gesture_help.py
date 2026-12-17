"""Read the maintained pointer contract as structured help data."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GestureHelpRow:
    id: str
    surface: str
    gesture: str
    behavior: str


_ROW = re.compile(r"^\| (GUI-[A-Z]+-\d{3}) \| (.*?) \| (.*?) \| (.*?) \|$")


_CONTRACT_NAME = "GUI_POINTER_INTERACTION_CONTRACT.md"


def _default_contract_paths() -> tuple[Path, ...]:
    """Packaged copy first (shipped in every build), then the repository source."""
    here = Path(__file__).resolve()
    return (
        here.parents[1] / "docs" / _CONTRACT_NAME,
        here.parents[3] / "docs" / "v2" / _CONTRACT_NAME,
    )


def load_gesture_help(contract: Path | None = None) -> tuple[GestureHelpRow, ...]:
    candidates = (contract,) if contract is not None else _default_contract_paths()
    path = next((p for p in candidates if p.is_file()), None)
    if path is None:
        # Help must never crash the app; an empty reference is shown instead.
        return ()
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = _ROW.match(line)
        if match:
            rows.append(GestureHelpRow(*match.groups()))
    return tuple(rows)
