"""Small, explicit feature-parity mapping and report generator."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Evidence:
    status: str
    qt: str
    wx: str
    tests: str
    justification: str = ""


FEATURE_EVIDENCE = {
    "GUI-WORKSPACE-001": Evidence("COVERED", "main_window.py", "wx_shell.py", "test_wx_shell.py; test_wx_layout_resize.py", "Integrated wx primary notebook embeds all seven workspace tabs; Terminal is the intentional wx-only extra tab."),
    "GUI-VISUAL-001": Evidence("PARTIAL", "audit/gui-screenshots/qt", "audit/gui-screenshots/wx", "test_wx_layout_resize.py", "Canonical screenshot set exists, but duplicate main/connection hashes prevent visual sign-off."),
    "GUI-SHELL-001": Evidence("COVERED", "app.py", "wx_shell.py", "test_cli_entrypoint.py"),
    "GUI-SHELL-002": Evidence("COVERED", "main_window.py", "wx_lifecycle.py", "test_app_updater.py"),
    "GUI-SHELL-003": Evidence("COVERED", "main_window.py", "wx_shell.py; wx_jobs.py; wx_lifecycle.py; wx_transfer_workspace.py", "test_wx_shell_p0.py; test_wx_shell_p0_stress.py", "Real wx shell/job event chains prove disappeared-job final-state lookup, translated terminal notifications, COMPLETING suppression, duplicate prevention, reconnect generation isolation, tray-unavailable tracking, EVT_CLOSE cleanup, blocked poll and active transfer shutdown races. Windows stress executed 100 terminal transitions, 100 duplicate-poll checks, 50 stale-session completions, 50 normal closes, 25 blocked-poll closes, 25 active-transfer closes, and 50 repeated shutdowns with all measured invariants at zero."),
    "GUI-I18N-001": Evidence("PARTIAL", "main_window.py", "wx_shell.py; wx_connection.py; wx_connection_dialog.py", "test_wx_connection_profiles.py; test_wx_i18n.py", "Connection labels are defined in EN/TR and runtime refresh is wired, but no human visual language-switch or DPI capture was produced."),
    "GUI-CONN-001": Evidence(
        "PARTIAL",
        "login_widget.py",
        "wx_connection.py; wx_connection_dialog.py",
        "test_wx_connection.py; test_wx_connection_profiles.py; test_wx_connection_real_ssh_r16.py",
        "Real wx event paths cover profile lifecycle, selection, controller state, and reconnect over disposable loopback SSH. Human desktop appearance and prompt capture remain pending.",
    ),
    "GUI-CONN-002": Evidence(
        "PARTIAL",
        "connection_dialog.py",
        "wx_connection.py; wx_connection_dialog.py",
        "test_wx_connection_profiles.py; test_optional_ssh_credentials.py; test_wx_connection_real_ssh_r16.py; test_wx_connection_negative_ssh_r16.py; test_ssh_jump_host_loopback.py",
        "Password, public-key, encrypted-key, MFA, host-key decisions, and jump-host forwarding use the SSH client with disposable loopback fixtures. Live HPC access and human prompt capture remain unavailable.",
    ),
    "GUI-CONN-003": Evidence(
        "PARTIAL",
        "connection_dialog.py",
        "wx_connection_dialog.py",
        "test_wx_connection_profiles.py; test_wx_connection_profiles_provider_storage.py; test_provider_capabilities.py; test_plugin_v2.py",
        "Builtin, plugin, and user declarative templates plus provenance and required project/account metadata are exercised. Installed-provider visual capture remains pending.",
    ),
    "GUI-CONN-004": Evidence(
        "PARTIAL",
        "quota_monitor.py",
        "wx_connection_dialog.py",
        "test_wx_connection_profiles.py; test_quota_monitor.py; test_quota_runtime.py; test_session_quota_r16.py; test_session_quota_r20.py; test_quota_real_ssh_r16.py; test_quota_bounded_wire_r16.py",
        "Fail-closed consent/backend/scope/timeout behavior and provider lookup are tested; NERSC quota commands run over disposable loopback SSH. LUMI, CINECA, and Pawsey adapters remain parse-only until their identity-bound query contracts are verified. A TRUBA quota backend is not implemented. No live provider endpoint is used or claimed, and live TRUBA validation remains BLOCKED_EXTERNAL.",
    ),
    "GUI-CONN-005": Evidence("COVERED", "login_widget.py", "wx_connection.py", "test_linux_x11.py; test_macos_x11.py"),
    "GUI-TERM-001": Evidence(
        "PARTIAL",
        "terminal_widget.py; terminal_header.py; terminal_bridge.py; assets/terminal/index.html+bridge.js+xterm.js+addon-fit.js",
        "wx_terminal.py; wx_terminal_webview.py",
        "test_wx_terminal.py; test_wx_embedded_terminal.py; test_wx_terminal_webview_bridge.py; test_wx_terminal_webview_output.py; test_wx_terminal_webview_input.py; test_wx_terminal_webview_readback.py; test_wx_terminal_webview_lifecycle.py; test_wx_terminal_parity_evidence.py; test_terminal_native_wire_r16.py; test_terminal_native_keyboard_acceptance_r19.py",
        "Linux run 47533342078/job 145715225056 passed xterm alternate-buffer readback and loopback SSH PTY paste/readback/resize (programmatic paste). The Windows11 SendInput test is automated native input, not physical-key acceptance. Windows/Linux packaged GUI evidence is not built because preflight failed; macOS packaged smoke failed closed at foreground confirmation. Packaged evidence and human acceptance remain PARTIAL.",
    ),
    "GUI-TERM-002": Evidence("COVERED", "main_window.py", "wx_shell.py; wx_local_files.py; wx_remote_files_view.py; wx_editor_view.py", "test_wx_term002.py; test_wx_terminal.py; test_wx_embedded_terminal.py", "Real wx production shell/file/editor paths plus unified terminal panel prove shell-script dispatch and shared Find/Clear/font behavior. 9 embedded tests cover detached+embedded parity."),
    "GUI-FILE-001": Evidence("COVERED", "local_dir_panel.py", "wx_local_files.py", "test_wx_local_files.py"),
    "GUI-FILE-002": Evidence("COVERED", "main_window.py", "wx_shell.py; wx_editor_windows.py; wx_editor_view.py; wx_remote_files_view.py", "test_wx_editor.py; test_wx_editor_window_parity.py; test_wx_remote_editor_flow.py; test_wx_editor_cross_view_actions.py", "Real wx tests cover shared primary editor reuse, standalone independence, dirty replacement, async remote loading, stale-result rejection, document-aware local/remote Submit/Run, cross-view safety, reconnect backend selection, in-flight session snapshot consistency, and worker-thread backend execution."),
    "GUI-FILE-003": Evidence("COVERED", "local_dir_panel.py; remote_dir_panel.py", "wx_local_files.py; wx_remote_files_view.py; wx_transfer_workspace.py; wx_shell.py", "test_wx_file_context_matrix.py; test_wx_file_keyboard_parity.py; test_wx_file_browser_tabs.py; test_wx_file_actions_lifecycle.py; test_wx_remote_move_undo.py; test_wx_file_transfer_integration.py; test_wx_transfer_conflict_ui.py; test_wx_transfer_ui_lifecycle.py; test_transfer_resume_semantics.py; test_wx_file_context_i18n.py; test_wx_file003_final_stress.py; test_wx_file003_navigation_stress.py; test_wx_file003_lifecycle_stress.py; test_wx_file003_transfer_stress.py", "Real wx event chains cover context targeting (unselected row, multiselection, background, keyboard), visible local and remote tabs with user-driven closing, off-GUI-thread listings, stale and cross-tab listing rejection, action-time target snapshots, Copy Path as clipboard-only, move history with Ctrl+Z undo, the keyboard matrix, and the TransferItem -> session controller -> backend chain with ask/overwrite/skip/rename/cancel plus direction-specific Resume. FTP and SFTP byte/protocol tests prove Overwrite and Resume differ. The modular stress campaign executed 200 right-click retargets, 100 local and 100 remote mutations, 200 target switches, 200 navigate/completion races, 50 browser open/close cycles, 25 blocked close-in-flight cases, 100 FILE transfer items and 50 unicode/space names with every measured invariant at zero and peak non-transfer mutation concurrency of 1 per browser. Measured on Windows only."),
    "GUI-XFER-001": Evidence("COVERED", "transfer_dialog.py", "wx_transfer_workspace.py", "test_wx_files_sync_compare.py; test_transfer_concurrency.py", "Wave 48: SyncRoots service local_to_remote/remote_to_local with guard prevents loops, failure recovery without wrong target. 4 sync tests."),
    "GUI-XFER-002": Evidence("COVERED", "ftp_widget.py", "wx_transfer_workspace.py", "test_wx_files_sync_compare.py; test_local_transfer_gate.py", "Wave 48: Compare directory_comparison service visible result, stale generation, close-in-flight safety. 4 compare tests."),
    "GUI-JOBS-001": Evidence("COVERED", "jobs_widget.py", "wx_jobs.py", "test_wx_jobs.py"),
    "GUI-JOBS-002": Evidence("COVERED", "jobs_outputs_widget.py", "wx_jobs.py", "test_wx_jobs_files_outputs.py; test_jobs_outputs_scroll.py; test_wx_jobs.py; test_wx_jobs_behavior.py", "Wave 50: Files tab lists job files via list_job_files, Outputs tab loads stdout/stderr via read_output with off-GUI-thread, stale generation, pause/resume and notebook isolation. 7 real-event tests."),
    "GUI-JOBS-003": Evidence("COVERED", "services/", "wx_jobs.py", "test_job_history_dashboard.py"),
    "GUI-JOBS-004": Evidence("COVERED", "walltime_suggestions.py", "wx_jobs.py", "test_walltime_suggestions.py"),
    "GUI-JOBS-005": Evidence(
        "COVERED",
        "services/selected_job_context.py",
        "services/selected_job_context.py; wx_jobs.py",
        "test_selected_job_context.py; test_wx_jobs_files_outputs.py; test_jobs_workspace_controllers.py",
        "Selected-job ownership is generation-safe and shared by output, file, and details actions.",
    ),
    "GUI-JOBS-006": Evidence(
        "COVERED",
        "jobs_widget.py",
        "wx_jobs.py; jobs/job_list_controller.py",
        "test_gui_verification.py; test_wx_jobs_files_outputs.py; test_jobs_workspace_controllers.py",
        "The wx Jobs table exposes the required columns and filter through its controller.",
    ),
    "GUI-JOBS-007": Evidence(
        "COVERED",
        "jobs_outputs_widget.py",
        "wx_jobs.py; services/output_channel_resolver.py; services/output_follower.py",
        "test_output_channel_resolver.py; test_output_follower.py; test_wx_jobs_files_outputs.py",
        "Zero-to-many output channels are resolved and followed with generation-safe deduplication.",
    ),
    "GUI-JOBS-008": Evidence(
        "COVERED",
        "services/file_filter_registry.py",
        "services/file_filter_registry.py; wx_remote_files_view.py",
        "test_file_filter_registry.py; test_wx_remote_file_actions_behavior.py",
        "Overlapping views share the same file-filter semantics.",
    ),
    "GUI-JOBS-009": Evidence(
        "COVERED",
        "jobs_outputs_widget.py",
        "wx_jobs.py; wx_remote_files_view.py",
        "test_wx_jobs_files_outputs.py; test_wx_file_browser_tabs_remote_tabs.py; test_wx_remote_file_actions_behavior.py; test_wx_jobs_files_session_replacement.py",
        "The Jobs Files tab composes the shared remote browser and rejects stale job results, including late listings after session replacement.",
    ),
    "GUI-JOBS-010": Evidence(
        "PARTIAL",
        "active provider output definitions",
        "wx_jobs.py; services/output_channel_resolver.py",
        "test_wx_jobs_files_outputs.py::test_wx_jobs_provider_output_definitions_refresh_after_session_replacement; tests/support/test_plugin_installer_shared.py::make_plugin_files",
        "The production callback resolves channel definitions from the active profile and a real wx test replaces the session before refreshing synthetic stdout/stderr definitions. The TRUBA-named plugin helper is a test fixture, not shipped provider data. No production TRUBA provider payload is present in this repository; installed provider streams remain unverified.",
    ),
    "GUI-EDIT-001": Evidence("COVERED", "editor_widget.py", "wx_editor.py", "test_wx_editor_tabs.py; test_wx_editor.py", "Wave 51: dynamic Notebook always present, dirty * markers, duplicate suppression, active switch, save/cancel handling, reorder, standalone independence. 11 real-event tests."),
    "GUI-EDIT-002": Evidence("COVERED", "main_window.py", "wx_shell.py; wx_editor_windows.py; wx_editor_view.py", "test_wx_editor_tabs.py; test_wx_editor.py; test_wx_editor_window_parity.py; test_wx_remote_editor_flow.py; test_wx_term002.py", "Wave 51: multi-doc save/dirty/close/reorder proven via Notebook events, standalone independence preserved."),
    "GUI-PLUGIN-001": Evidence("COVERED", "plugin_manager_dialog.py", "wx_plugins.py", "test_wx_plugins.py"),
    "GUI-PLUGIN-002": Evidence("COVERED", "ansys_lint_results_dialog.py", "wx_ansys_view.py; wx_ansys.py", "test_wx_ansys_view.py; test_wx_ansys.py", "Wave 54: real wx event -> file_chooser seam -> WxAnsysModel -> engine -> visible ListCtrl with grouped severity, details, copy/docs, EN/TR and close-in-flight safety. 8 view tests + 2 model tests."),
    "GUI-SET-001": Evidence(
        "COVERED",
        "retired Qt Settings dialog",
        "wx_settings.py; wx_settings_view.py; wx_settings_preferences.py; wx_shortcut_editor.py; wx_shortcuts.py",
        "test_wx_settings.py; test_wx_settings_preferences_native.py; test_wx_settings_speed_native.py; test_wx_shortcut_preferences.py; test_transfer_speed_test.py; test_transfer_speed_test_ssh_wire.py",
        "wx covers global/profile preference controls, runtime language changes, refresh/live tracking, transfer mode and checksum, terminal graphics reset, remote cache clearing, remote path defaults, asynchronous speed testing, file associations, Smart Open reset, Apply/Cancel, profile/plugin preservation, and editable persisted shortcuts. Applying shortcut changes refreshes shell accelerators on the wx event loop.",
    ),
    "GUI-LOG-001": Evidence("COVERED", "wx_logs_view.py", "wx_logs.py", "test_wx_logs.py; test_wx_logs_groups.py"),
    "GUI-HELP-001": Evidence("COVERED", "help_dialog.py", "wx_help.py", "test_wx_help.py"),
    "GUI-A11Y-001": Evidence("PARTIAL", "GUI_FEATURE_PARITY_BASELINE.md", "wx_connection.py; wx_connection_dialog.py", "test_wx_a11y.py; test_wx_connection_profiles.py", "Connection controls have visible labels, keyboard equivalents, focus/error handling, textual states, and named primary actions; no human keyboard/screen-reader audit was performed."),
}


def baseline_ids(text: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(re.findall(r"GUI-[A-Z0-9]+-\d{3}", text)))


def render_status(baseline: str, mapping: dict[str, Evidence] | None = None) -> str:
    evidence = FEATURE_EVIDENCE if mapping is None else mapping
    ids = baseline_ids(baseline)
    missing = [item for item in ids if item not in evidence]
    if missing:
        raise ValueError("missing parity mapping: " + ", ".join(missing))
    for item in ids:
        row = evidence[item]
        if row.status == "INTENTIONALLY_CHANGED" and not row.justification.strip():
            raise ValueError(f"missing intentional-change justification: {item}")
    lines = ["# V2 Parity Status", "", "Automated evidence only; manual-only behavior is never marked covered.", "", "| ID | Status | Qt evidence | wx evidence | Tests |", "|---|---|---|---|---|"]

    def render_row(item: str) -> str:
        row = evidence[item]
        tests = row.tests
        if row.justification.strip():
            tests = f"{tests} — {row.justification}"
        return f"| {item} | {row.status} | {row.qt} | {row.wx} | {tests} |"

    lines.extend(render_row(item) for item in ids)
    return "\n".join(lines) + "\n"


__all__ = ["Evidence", "FEATURE_EVIDENCE", "baseline_ids", "render_status"]
