import json
import hashlib
import subprocess

import pytest

pytestmark = pytest.mark.audit

from scripts.qt_removal_gate import (
    MANUAL_CHECKS,
    PACKAGED_CHECKS,
    PackagingScanError,
    SourceScanError,
    _relevant_dirty_files,
    dependency_records,
    evaluate_gate,
    git_tracked_files,
    packaging_blockers,
    production_qt_imports,
    read_manual_evidence,
    read_packaged_evidence,
)
from scripts.package_source_identity import source_fingerprint

SHA = "a" * 40


def git_fixture(tmp_path, files):
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "Gate Test"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-m", "fixture"], cwd=tmp_path, check=True, capture_output=True)
    return tmp_path


def gate(**overrides):
    values = {"p0": {"GUI-TEST-001": "COVERED"}, "qt_imports": [], "qt_dependencies": [], "qt_packaging": [], "default_runtime": "wx", "packaged": {p: "PASS" for p in ("windows", "linux", "macos")}, "manual": {p: "PASS" for p in ("windows", "linux", "macos")}, "commit": SHA}
    values.update(overrides)
    return evaluate_gate(**values)


def evidence(path, schema, platform, check_names, **extra):
    data = {"schema": schema, "commit": SHA, "generated_at": "2026-01-01T00:00:00Z", "platform": platform, "architecture": "x86_64", "artifact": "app", "artifact_sha256": "b" * 64, "result": "PASS", "checks": {name: "PASS" for name in check_names}}
    data.update(extra)
    path.write_text(json.dumps(data), encoding="utf-8")


def test_tracked_source_scan_ignores_comments_and_untracked_file(tmp_path):
    root = git_fixture(tmp_path, {"src/hpc_gui/safe.py": '"""PySide6 mention."""\n# import PySide6\n'})
    (root / "src/hpc_gui/local_test.py").write_text("import PySide6\n", encoding="utf-8")
    assert production_qt_imports(root) == []
    tracked = root / "src/hpc_gui/bad.py"
    tracked.write_text("import PySide6.QtWidgets\nfrom PySide6.QtCore import QObject\n", encoding="utf-8")
    subprocess.run(["git", "add", str(tracked)], cwd=root, check=True)
    assert [item["import"] for item in production_qt_imports(root)] == ["PySide6.QtWidgets", "PySide6.QtCore"]


def test_source_scan_fails_closed_for_tracked_parse_error(tmp_path):
    root = git_fixture(tmp_path, {"src/hpc_gui/broken.py": "import PySide6\ndef (\n"})
    with pytest.raises(SourceScanError, match=r"src/hpc_gui/broken.py.*SyntaxError"):
        production_qt_imports(root)


def test_source_scan_fails_closed_for_read_error(tmp_path, monkeypatch):
    root = git_fixture(tmp_path, {"src/hpc_gui/broken.py": "import PySide6\n"})
    original = type((root / "src/hpc_gui/broken.py")).read_text

    def failing_read(path, *args, **kwargs):
        if path.name == "broken.py":
            raise OSError("simulated read failure")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(type(root / "src/hpc_gui/broken.py"), "read_text", failing_read)
    with pytest.raises(SourceScanError, match="simulated read failure"):
        production_qt_imports(root)


def test_git_tracked_enumeration_rejects_git_failure(tmp_path, monkeypatch):
    # tmp_path may sit inside a checkout (e.g. --basetemp under .tmp/); stop git from finding it.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    with pytest.raises(Exception):
        git_tracked_files(tmp_path)


def test_ignored_lock_does_not_contaminate_dependency_scan(tmp_path):
    root = git_fixture(tmp_path, {"pyproject.toml": "dependencies = ['PySide6']\n", "requirements.txt": "PySide6\n", "requirements-release.lock": "PySide6\n"})
    before = dependency_records(root)
    (root / ".gitignore").write_text("uv.lock\n", encoding="utf-8")
    (root / "uv.lock").write_text("PySide6\nshiboken6\n", encoding="utf-8")
    assert dependency_records(root) == before


def test_dependency_family_is_detected_from_release_lock(tmp_path):
    root = git_fixture(tmp_path, {"requirements-release.lock": "PySide6\nPySide6_Addons\nPySide6_Essentials\nshiboken6\n"})
    assert {item["normalized"] for item in dependency_records(root)} == {"pyside6", "pyside6-addons", "pyside6-essentials", "shiboken6"}


def test_ignored_spec_does_not_contaminate_packaging_scan(tmp_path):
    root = git_fixture(tmp_path, {"build/windows/gui.spec": "hiddenimports=['PySide6.QtCore']\n"})
    before = packaging_blockers(root)
    (root / ".gitignore").write_text("build/generated/\n", encoding="utf-8")
    generated = root / "build/generated/copy.spec"
    generated.parent.mkdir(parents=True)
    generated.write_text("hiddenimports=['PySide6.QtWidgets']\n", encoding="utf-8")
    assert packaging_blockers(root) == before


def test_packaging_patterns_and_cli_excludes(tmp_path):
    root = git_fixture(tmp_path, {"build/gui.spec": "hiddenimports = sorted({'PySide6.QtCore'})\nbinaries = collect_dynamic_libs('shiboken6')\nhiddenimports.extend(['PySide6.QtWidgets'])\nAnalysis(hiddenimports=['PySide6.QtGui'])\n", "build/cli.spec": "Analysis(excludes=['PySide6', 'shiboken6'])\n"})
    refs = {item["reference"] for item in packaging_blockers(root)}
    assert refs == {"PySide6.QtCore", "shiboken6", "PySide6.QtWidgets", "PySide6.QtGui"}


def test_spec_scan_fails_closed_for_tracked_parse_error(tmp_path):
    root = git_fixture(tmp_path, {"build/windows/broken.spec": "hiddenimports = [\n"})
    with pytest.raises(PackagingScanError, match=r"build/windows/broken.spec.*SyntaxError"):
        packaging_blockers(root)


def test_dirty_gate_script_and_staged_changes_block(tmp_path):
    root = git_fixture(tmp_path, {"scripts/qt_removal_gate.py": "print('gate')\n", "notes.txt": "ok\n"})
    gate_script = root / "scripts/qt_removal_gate.py"
    gate_script.write_text("print('changed')\n", encoding="utf-8")
    assert "scripts/qt_removal_gate.py" in _relevant_dirty_files(root)
    subprocess.run(["git", "add", str(gate_script)], cwd=root, check=True)
    assert "scripts/qt_removal_gate.py" in _relevant_dirty_files(root)


def test_untracked_irrelevant_and_ignored_tmp_do_not_block(tmp_path):
    root = git_fixture(tmp_path, {"notes.txt": "ok\n", ".gitignore": "/.tmp/\n"})
    (root / "notes.local").write_text("local\n", encoding="utf-8")
    tmp = root / ".tmp"
    tmp.mkdir()
    (tmp / "ignored.txt").write_text("do not inspect\n", encoding="utf-8")
    assert _relevant_dirty_files(root) == []


def _package_evidence(path, root, commit, *, schema="wx-packaged-smoke/2", **extra):
    artifact = root / "dist" / "app.exe"
    artifact.parent.mkdir(parents=True, exist_ok=True)
    if not artifact.exists():
        artifact.write_bytes(b"verified package")
    data = {
        "schema": schema,
        "commit": commit,
        "generated_at": "2026-01-01T00:00:00Z",
        "platform": "windows",
        "architecture": "x86_64",
        "artifact": "app.exe",
        "artifact_path": "dist/app.exe",
        "artifact_sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
        "source_fingerprint": source_fingerprint(root),
        "result": "PASS",
        "checks": {name: "PASS" for name in PACKAGED_CHECKS},
    }
    data.update(extra)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


def _head(root):
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True,
                          capture_output=True, text=True).stdout.strip()


def test_evidence_validator_matrix(tmp_path):
    root = git_fixture(tmp_path / "repo", {"src/app.py": "print('app')\n"})
    commit = _head(root)
    missing = root / "build/audit/missing.json"
    assert read_packaged_evidence(missing, "windows", commit, root)[0] == "MISSING"
    path = root / "build/audit/evidence.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{", encoding="utf-8")
    assert read_packaged_evidence(path, "windows", commit, root)[0] == "INVALID"
    data = _package_evidence(path, root, commit, schema="wrong/1")
    assert read_packaged_evidence(path, "windows", commit, root)[0] == "INVALID"
    data = _package_evidence(path, root, commit)
    data["commit"] = "short"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert read_packaged_evidence(path, "windows", commit, root)[0] == "STALE"
    data = _package_evidence(path, root, commit, platform="linux")
    assert read_packaged_evidence(path, "windows", commit, root)[0] == "FAIL"
    data["platform"] = "windows"
    for key, value, expected in (("result", "FAIL", "FAIL"), ("result", "UNVERIFIED", "FAIL"), ("artifact", "", "INVALID"), ("artifact_sha256", "1234", "INVALID"), ("artifact_sha256", "z" * 64, "INVALID")):
        candidate = dict(data)
        candidate[key] = value
        path.write_text(json.dumps(candidate), encoding="utf-8")
        assert read_packaged_evidence(path, "windows", commit, root)[0] == expected
    for value in ("FAIL", "UNVERIFIED"):
        candidate = dict(data)
        candidate["checks"] = {name: "PASS" for name in PACKAGED_CHECKS}
        candidate["checks"]["process_started"] = value
        path.write_text(json.dumps(candidate), encoding="utf-8")
        assert read_packaged_evidence(path, "windows", commit, root)[0] == "INVALID"
    candidate = dict(data)
    candidate.pop("commit")
    path.write_text(json.dumps(candidate), encoding="utf-8")
    assert read_packaged_evidence(path, "windows", commit, root)[0] == "STALE"
    candidate = dict(data)
    candidate["commit"] = "c" * 40
    path.write_text(json.dumps(candidate), encoding="utf-8")
    assert read_packaged_evidence(path, "windows", commit, root)[0] == "STALE"
    _package_evidence(path, root, commit)
    assert read_packaged_evidence(path, "windows", commit, root)[0] == "PASS"


@pytest.mark.parametrize("missing_check", ["settings_opened", "reconnect_fresh_identity"])
def test_packaged_evidence_requires_every_smoke_check(tmp_path, missing_check):
    root = git_fixture(tmp_path / "repo", {"src/app.py": "print('app')\n"})
    path = root / "build/audit/evidence.json"
    commit = _head(root)
    data = _package_evidence(path, root, commit)
    data["checks"].pop(missing_check)
    path.write_text(json.dumps(data), encoding="utf-8")

    status, reason = read_packaged_evidence(path, "windows", commit, root)

    assert status == "INVALID"
    assert missing_check in reason


def test_packaged_evidence_survives_docs_only_commit_but_not_source_change(tmp_path):
    root = git_fixture(tmp_path / "repo", {
        "src/app.py": "print('app')\n",
        "docs/v2/V2_PRE_MANUAL_ACCEPTANCE_HANDOFF.md": "pending\n",
    })
    path = root / "build/audit/evidence.json"
    first_commit = _head(root)
    _package_evidence(path, root, first_commit)

    (root / "docs/v2/V2_PRE_MANUAL_ACCEPTANCE_HANDOFF.md").write_text("completed details\n", encoding="utf-8")
    subprocess.run(["git", "add", "docs/v2/V2_PRE_MANUAL_ACCEPTANCE_HANDOFF.md"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-m", "update handoff"], cwd=root, check=True, capture_output=True)
    docs_commit = _head(root)
    assert docs_commit != first_commit
    assert read_packaged_evidence(path, "windows", docs_commit, root) == ("PASS", None)

    (root / "src/app.py").write_text("print('changed')\n", encoding="utf-8")
    subprocess.run(["git", "add", "src/app.py"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-m", "change source"], cwd=root, check=True, capture_output=True)
    assert read_packaged_evidence(path, "windows", _head(root), root)[0] == "STALE"


def test_packaged_evidence_checks_artifact_bytes_and_path(tmp_path):
    root = git_fixture(tmp_path / "repo", {"src/app.py": "print('app')\n"})
    path = root / "build/audit/evidence.json"
    commit = _head(root)
    data = _package_evidence(path, root, commit)
    artifact = root / data["artifact_path"]
    artifact.write_bytes(b"replaced package")
    assert read_packaged_evidence(path, "windows", commit, root)[0] == "STALE"

    data["artifact_path"] = "../outside.exe"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert read_packaged_evidence(path, "windows", commit, root)[0] == "INVALID"

    data["artifact_path"] = "dist/app.exe"
    artifact.unlink()
    path.write_text(json.dumps(data), encoding="utf-8")
    assert read_packaged_evidence(path, "windows", commit, root)[0] == "STALE"


def test_manual_evidence_requires_audit_fields(tmp_path):
    path = tmp_path / "manual.json"
    evidence(path, "wx-manual-parity/1", "windows", MANUAL_CHECKS)
    assert read_manual_evidence(path, "windows", SHA)[0] == "INVALID"
    evidence(path, "wx-manual-parity/1", "windows", MANUAL_CHECKS, tester="", tested_at="bad")
    assert read_manual_evidence(path, "windows", SHA)[0] == "INVALID"
    evidence(path, "wx-manual-parity/1", "windows", MANUAL_CHECKS, tester="manual-win", tested_at="2026-09-02T15:30:00+03:00")
    assert read_manual_evidence(path, "windows", SHA)[0] == "PASS"
    evidence(path, "wx-manual-parity/1", "windows", MANUAL_CHECKS, tester="manual-win", tested_at="2026-09-02T12:30:00Z")
    assert read_manual_evidence(path, "windows", SHA)[0] == "PASS"
    evidence(path, "wx-manual-parity/1", "windows", MANUAL_CHECKS, tester="   ", tested_at="2026-09-02T15:30:00+03:00")
    assert read_manual_evidence(path, "windows", SHA)[0] == "INVALID"
    evidence(path, "wx-manual-parity/1", "windows", MANUAL_CHECKS, tester="manual-win", tested_at="2026-09-02T15:30:00")
    assert read_manual_evidence(path, "windows", SHA)[0] == "INVALID"


def test_gate_requires_platforms_runtime_p0_and_clean_tree():
    assert gate(default_runtime="qt")[0] == "NO-GO"
    assert gate(p0={"GUI-TEST-001": "UNVERIFIED"})[0] == "NO-GO"
    assert gate(packaged={"windows": "PASS", "linux": "MISSING", "macos": "MISSING"})[0] == "NO-GO"
    assert gate(dirty_relevant=["src/hpc_gui/runtime.py"])[0] == "NO-GO"


def test_true_go_fixture():
    assert gate()[0] == "GO"


def test_source_scan_detects_literal_dynamic_qt_imports(tmp_path):
    root = git_fixture(tmp_path, {
        "src/hpc_gui/dynamic.py": (
            "import importlib as loader\n"
            "from importlib import import_module as load\n"
            "import PyQt5.QtWidgets\n"
            "loader.import_module('PySide6.QtCore')\n"
            "load(name='PyQt6.QtGui')\n"
            "__import__('shiboken6')\n"
            "load('wx')\n"
            "note = 'PySide6.QtWidgets'\n"
        ),
    })
    assert {row["import"] for row in production_qt_imports(root)} == {
        "PyQt5.QtWidgets", "PySide6.QtCore", "PyQt6.QtGui", "shiboken6",
    }


def test_pyqt_dependency_and_packaging_families_are_detected(tmp_path):
    root = git_fixture(tmp_path, {
        "requirements-release.lock": "PyQt5==5.15\nPyQt6-sip==13.9\n",
        "build/gui.spec": "hiddenimports=['PyQt6.QtWidgets']\n",
        "build/cli.spec": "Analysis(excludes=['PyQt5'])\n",
    })
    assert {row["normalized"] for row in dependency_records(root)} == {
        "pyqt5", "pyqt6-sip",
    }
    assert {row["reference"] for row in packaging_blockers(root)} == {
        "PyQt6.QtWidgets",
    }
