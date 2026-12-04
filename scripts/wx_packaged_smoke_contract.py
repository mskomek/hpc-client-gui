"""Shared required checks for packaged wx smoke evidence."""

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
