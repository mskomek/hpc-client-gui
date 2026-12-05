"""JUnit report paths and manifests for the release suite runner."""

import json
from pathlib import Path

import pytest

from scripts.release_test_junit import prepare_junit_commands


@pytest.mark.unit
@pytest.mark.semantic
def test_junit_paths_are_unique_and_map_to_each_pytest_partition(tmp_path: Path):
    commands = [
        ("python", "scripts/check_i18n.py"),
        ("python", "-m", "pytest", "-q", "tests"),
        ("python", "-m", "pytest", "-q", "tests/test_widget.py"),
    ]
    output_dir = tmp_path / "junit"

    updated = prepare_junit_commands(commands, output_dir)

    assert updated[0] == commands[0]
    reports = [
        next(arg for arg in command if arg.startswith("--junitxml="))
        for command in updated[1:]
    ]
    assert len(set(reports)) == 2
    manifest = json.loads(
        (output_dir / "junit-manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["pytest_partition_count"] == 2
    assert [item["selector"] for item in manifest["partitions"]] == [
        "tests",
        "tests/test_widget.py",
    ]


@pytest.mark.unit
@pytest.mark.semantic
def test_junit_output_does_not_overwrite_existing_evidence(tmp_path: Path):
    output_dir = tmp_path / "junit"
    output_dir.mkdir()
    existing = output_dir / "partition-0000.xml"
    existing.write_text("previous run", encoding="utf-8")

    with pytest.raises(FileExistsError, match="already exists"):
        prepare_junit_commands([("python", "-m", "pytest", "tests")], output_dir)

    assert existing.read_text(encoding="utf-8") == "previous run"
