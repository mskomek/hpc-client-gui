from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "release.yml"


def test_release_workflow_smokes_windows_onedir_and_retains_evidence() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert "--artifact dist/hpc-client-gui/hpc-client-gui.exe" in workflow
    assert "--platform windows" in workflow
    assert "windows-wx-packaged-smoke.json" in workflow
    assert "steps.build-windows-release.outcome == 'success'" in workflow


def test_release_workflow_smokes_both_macos_app_bundles_and_retains_evidence() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")
    app_binary = 'dist/HPC Client GUI.app/Contents/MacOS/HPC Client GUI'
    assert workflow.count(f'--artifact "{app_binary}"') == 2
    # Two smoke inputs, two bundle-size probes, and two retained executables.
    assert workflow.count(app_binary) == 6
    assert "--platform macos" in workflow
    assert "macos-arm64-wx-packaged-smoke.runtime.json" in workflow
    assert "macos-x86_64-wx-packaged-smoke.runtime.json" in workflow
    assert "steps.build-macos-arm64-release.outcome == 'success'" in workflow
    assert "steps.build-macos-x86_64-release.outcome == 'success'" in workflow


def test_linux_release_smokes_use_private_xvfb_with_openbox() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert "openbox x11-utils" in workflow
    assert workflow.count("bash scripts/run_x11_smoke_with_openbox.sh") == 3
    assert workflow.count("-screen 0 2560x1600x24 -nolisten tcp") == 3
