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


def has_candidate_executable_format(artifact: Path, platform_name: str) -> bool:
    """Reject scripts and other non-executable files at canonical package paths."""
    try:
        size = artifact.stat().st_size
        with artifact.open("rb") as source:
            header = source.read(64)
            if platform_name == "windows":
                if size < 0x40 or header[:2] != b"MZ":
                    return False
                pe_offset = int.from_bytes(header[0x3C:0x40], "little")
                if pe_offset < 0x40 or pe_offset + 6 > size or pe_offset > 1 << 20:
                    return False
                source.seek(pe_offset)
                signature = source.read(6)
                return signature[:4] == b"PE\0\0" and int.from_bytes(
                    signature[4:6], "little"
                ) == 0x8664
            if platform_name == "linux":
                return (
                    size >= 64
                    and header[:4] == b"\x7fELF"
                    and header[4:7] == b"\x02\x01\x01"
                    and int.from_bytes(header[16:18], "little") in (2, 3)
                    and int.from_bytes(header[18:20], "little") == 0x3E
                )
            if platform_name == "macos":
                return (
                    size >= 32
                    and header[:4] == b"\xcf\xfa\xed\xfe"
                    and int.from_bytes(header[4:8], "little") in (0x01000007, 0x0100000C)
                    and int.from_bytes(header[12:16], "little") == 2
                )
    except OSError:
        return False
    return False
