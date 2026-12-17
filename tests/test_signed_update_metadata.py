from __future__ import annotations

from pathlib import Path

import pytest

from scripts.generate_signed_update_metadata import _identity, build_metadata


@pytest.mark.release
def test_signed_update_metadata_includes_appimage_and_skips_retired_formats(tmp_path: Path):
    (tmp_path / "hpc-client-gui-1.5.9-x86_64.AppImage").write_bytes(b"appimage")
    (tmp_path / "hpc-client-gui_1.5.9_amd64.deb").write_bytes(b"deb")
    (tmp_path / "hpc-client-gui-1.5.9.flatpak").write_bytes(b"flatpak")

    metadata = build_metadata(tmp_path, "1.5.9")

    assert [item["file"] for item in metadata["artifacts"]] == [
        "hpc-client-gui-1.5.9-x86_64.AppImage"
    ]
    assert metadata["artifacts"][0]["kind"] == "linux-appimage"


@pytest.mark.release
def test_signed_update_identity_rejects_retired_formats():
    with pytest.raises(ValueError, match="unsupported update artifact format"):
        _identity(Path("hpc-client-gui_1.5.9_amd64.deb"))
