"""Shared check and artifact-path contract for packaged wx smoke evidence."""

from pathlib import Path

REQUIRED_CHECKS = (
    "process_started",
    "wx_runtime_started",
    "main_frame_created",
    "settings_opened",
    "terminal_readback",
    "pty_input_output",
    "pty_resize",
    "remote_file_roundtrip",
    "job_roundtrip",
    "reconnect_fresh_identity",
    "files_surface",
    "editor_surface",
    "jobs_surface",
    "plugin_ansys_surface",
    "diagnostics_updater_surface",
    "files_controls",
    "editor_controls",
    "jobs_controls",
    "editor_roundtrip",
    "transfer_queue_render",
    "clean_shutdown",
)
EVIDENCE_CHECKS = REQUIRED_CHECKS + ("source_identity", "artifact_integrity")


def is_candidate_package_path(artifact_path: str, platform_name: str) -> bool:
    """Accept only the artifact paths emitted by the release build workflow."""
    parts = Path(artifact_path).parts
    if platform_name == "windows":
        return parts == ("dist", "hpc-client-gui", "hpc-client-gui.exe")
    if platform_name == "linux":
        if parts == ("dist", "hpc-client-gui", "hpc-client-gui"):
            return True
        if len(parts) == 4 and parts[1] == "releases" and parts[2].startswith("v"):
            version = parts[2][1:]
            return bool(version) and parts[3] == (
                f"hpc-client-gui-{version}-x86_64.AppImage"
            )
    if platform_name == "macos":
        return parts == (
            "dist",
            "HPC Client GUI.app",
            "Contents",
            "MacOS",
            "HPC Client GUI",
        )
    return False
