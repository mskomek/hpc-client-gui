"""The preserved Qt interface stays outside production and default CI."""

from __future__ import annotations

import tomllib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.audit
@pytest.mark.contract
def test_legacy_qt_sources_and_tests_have_separate_roots() -> None:
    assert not (ROOT / "src" / "hpc_gui" / "ui").exists()
    assert (ROOT / "legacy_qt" / "hpc_gui" / "ui").is_dir()
    assert (ROOT / "tests_legacy_qt" / "pytest.ini").is_file()
    assert (ROOT / "legacy_qt" / "requirements-test.lock").is_file()


@pytest.mark.audit
@pytest.mark.contract
def test_legacy_qt_api_contracts_follow_the_isolated_source_tree() -> None:
    contract = json.loads(
        (ROOT / "docs" / "architecture" / "public-api-contracts.json").read_text(
            encoding="utf-8"
        )
    )
    modules = contract["modules"]

    assert not any(path.startswith("src/hpc_gui/ui/") for path in modules)
    assert "legacy_qt/hpc_gui/ui/dialogs/connection_dialog.py" in modules
    assert "legacy_qt/hpc_gui/ui/dialogs/transfer_dialog.py" in modules
    assert "legacy_qt/hpc_gui/ui/widgets/jobs_outputs_widget.py" in modules


@pytest.mark.audit
@pytest.mark.contract
def test_runtime_and_default_release_workflow_do_not_declare_or_install_qt() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    workflow = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")

    assert all("PySide6" not in item for item in project["project"]["dependencies"])
    assert "legacy-qt" not in project["project"].get("optional-dependencies", {})
    assert "PySide6" not in workflow
    assert "QT_QPA_PLATFORM" not in workflow
    assert "HPC_GUI_DISABLE_WEBENGINE" not in workflow


@pytest.mark.audit
@pytest.mark.contract
def test_optional_qt_suite_selects_only_explicit_qt_marked_cases() -> None:
    config = (ROOT / "tests_legacy_qt" / "pytest.ini").read_text(encoding="utf-8")
    suite = (ROOT / "scripts" / "release_test_suite.py").read_text(encoding="utf-8")

    assert "addopts = -m qt" in config
    assert "tests_legacy_qt" not in suite
@pytest.mark.audit
@pytest.mark.contract
def test_legacy_qt_support_imports_are_outside_active_test_tree() -> None:
    import ast

    legacy_modules = {
        "support.ftp_widget_test_support",
        "support.test_jobs_outputs_scroll_shared",
    }
    offenders = []
    for path in (ROOT / "tests").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        if any(
            isinstance(node, ast.ImportFrom) and node.module in legacy_modules
            for node in ast.walk(tree)
        ):
            offenders.append(path.relative_to(ROOT).as_posix())

    assert not offenders
    assert (ROOT / "tests_legacy_qt" / "support" / "ftp_widget_test_support.py").is_file()
    assert (ROOT / "tests_legacy_qt" / "support" / "test_jobs_outputs_scroll_shared.py").is_file()
