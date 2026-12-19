from pathlib import Path

import pytest

from hpc_gui.services.gesture_help import load_gesture_help

pytestmark = pytest.mark.contract


def test_gesture_help_is_generated_from_contract():
    rows = load_gesture_help()
    ids = {row.id for row in rows}
    assert len(rows) >= 20
    assert len(ids) == len(rows)
    assert "GUI-FILE-014" in ids
    assert "GUI-XFER-010" in ids
    assert "GUI-JOBS-010" in ids
    assert any(row.id == "GUI-EDIT-013" and "No current" in row.behavior for row in rows)


def test_gesture_help_keeps_directories_jobs_difference_and_no_new_gesture_source():
    rows = load_gesture_help(Path("docs/v2/GUI_POINTER_INTERACTION_CONTRACT.md"))
    jobs = next(row for row in rows if row.id == "GUI-JOBS-010")
    assert "Directories" in jobs.behavior and "Jobs" in jobs.behavior
    assert not any(row.gesture.startswith("Added") for row in rows)


def test_packaged_contract_copy_matches_the_source_of_truth():
    root = Path(__file__).resolve().parents[1]
    packaged = root / "src" / "hpc_gui" / "docs" / "GUI_POINTER_INTERACTION_CONTRACT.md"
    source = root / "docs" / "v2" / "GUI_POINTER_INTERACTION_CONTRACT.md"

    def normalize(path):
        return path.read_text(encoding="utf-8").replace("\r\n", "\n")

    assert normalize(packaged) == normalize(source)


def test_default_lookup_prefers_the_packaged_copy():
    from hpc_gui.services import gesture_help

    first = gesture_help._default_contract_paths()[0]
    assert first.parent.name == "docs" and first.parent.parent.name == "hpc_gui"


def test_missing_contract_returns_empty_reference(tmp_path):
    assert load_gesture_help(tmp_path / "missing.md") == ()
