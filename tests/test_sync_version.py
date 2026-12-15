from pathlib import Path

import pytest

from scripts.sync_version import sync_version

pytestmark = pytest.mark.release


def test_sync_version_updates_all_runtime_declarations(tmp_path: Path):
    files = {
        "pyproject.toml": 'version = "1.0.0"\n',
        "src/hpc_gui/__init__.py": "__version__ = '1.0.0'\n",
        "src/hpc_gui/cli/_contracts.py": 'CLI_VERSION = "1.0.0"\n',
        "build/windows/version_info.txt": "filevers=(1, 0, 0, 0)\nprodvers=(1, 0, 0, 0)\nStringStruct('FileVersion', '1.0.0')\nStringStruct('ProductVersion', '1.0.0')\n",
        "build/macos/hpc-client-gui.spec": 'os.environ.get("APP_VERSION", "1.0.0")\n',
        "docs/wiki/Release-History.md": "current version is **1.0.0**\n",
        "docs/wiki/Release-History-TR.md": "Geçerli sürüm **1.0.0**\n",
        "docs/wiki/Compatibility-and-Support-Matrix.md": "Current version: **1.0.0**\n",
        "docs/wiki/Compatibility-and-Support-Matrix-TR.md": "Geçerli sürüm: **1.0.0**\n",
        "docs/wiki/Installation-Windows.md": "download the Windows ZIP for version 1.0.0.\n",
        "docs/wiki/Installation-Windows-TR.md": "1.0.0 sürümü için Windows ZIP dosyasını indirin.\n",
        "docs/wiki/Installation-Linux.md": "For version 1.0.0: hpc-client-gui-1.0.0-x86_64.AppImage\n",
        "docs/wiki/Installation-Linux-TR.md": "1.0.0 sürümü için hpc-client-gui-1.0.0-x86_64.AppImage\n",
    }
    for relative, content in files.items():
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    sync_version(tmp_path, "2.3.4")
    assert 'version = "2.3.4"' in (tmp_path / "pyproject.toml").read_text()
    assert "__version__ = '2.3.4'" in (tmp_path / "src/hpc_gui/__init__.py").read_text()
    assert "CLI_VERSION = \"2.3.4\"" in (tmp_path / "src/hpc_gui/cli/_contracts.py").read_text()
    assert "filevers=(2, 3, 4, 0)" in (tmp_path / "build/windows/version_info.txt").read_text()
    assert "Current version: **2.3.4**" in (tmp_path / "docs/wiki/Compatibility-and-Support-Matrix.md").read_text()
    assert "Geçerli sürüm: **2.3.4**" in (tmp_path / "docs/wiki/Compatibility-and-Support-Matrix-TR.md").read_text(encoding="utf-8")
    assert "version 2.3.4" in (tmp_path / "docs/wiki/Installation-Windows.md").read_text()
    assert "2.3.4 sürümü için" in (tmp_path / "docs/wiki/Installation-Windows-TR.md").read_text(encoding="utf-8")
    assert "hpc-client-gui-2.3.4-x86_64.AppImage" in (tmp_path / "docs/wiki/Installation-Linux.md").read_text()
    assert "hpc-client-gui-2.3.4-x86_64.AppImage" in (tmp_path / "docs/wiki/Installation-Linux-TR.md").read_text(encoding="utf-8")
