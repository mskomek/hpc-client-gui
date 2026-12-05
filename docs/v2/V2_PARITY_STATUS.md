# V2 Parity Status

Automated evidence only; manual-only behavior is never marked covered.

| ID | Status | Qt evidence | wx evidence | Tests |
|---|---|---|---|---|
| GUI-WORKSPACE-001 | COVERED | main_window.py | wx_shell.py | test_wx_shell.py; test_wx_layout_resize.py |
| GUI-VISUAL-001 | PARTIAL | audit/gui-screenshots/qt | audit/gui-screenshots/wx | test_wx_layout_resize.py |
| GUI-SHELL-001 | COVERED | app.py | wx_shell.py | test_cli_entrypoint.py |
| GUI-SHELL-002 | COVERED | main_window.py | wx_lifecycle.py | test_app_updater.py |
| GUI-SHELL-003 | COVERED | main_window.py | wx_shell.py; wx_jobs.py; wx_lifecycle.py; wx_transfer_workspace.py | test_wx_shell_p0.py; test_wx_shell_p0_stress.py |
| GUI-CONN-001 | PARTIAL | login_widget.py | wx_connection.py; wx_connection_dialog.py | test_wx_connection.py; test_wx_connection_profiles.py; test_wx_connection_71_2.py |
| GUI-CONN-002 | PARTIAL | connection_dialog.py | wx_connection.py; wx_connection_dialog.py | test_wx_connection_profiles.py; test_optional_ssh_credentials.py; test_wx_connection_71_2.py |
| GUI-CONN-003 | PARTIAL | connection_dialog.py | wx_connection_dialog.py | test_wx_connection_profiles.py; test_provider_capabilities.py; test_plugin_v2.py; test_wx_connection_71_2.py |
| GUI-CONN-004 | PARTIAL | quota_monitor.py | wx_connection_dialog.py | test_wx_connection_profiles.py; test_quota_monitor.py; test_quota_runtime.py |
| GUI-CONN-005 | COVERED | login_widget.py | wx_connection.py | test_linux_x11.py; test_macos_x11.py |
| GUI-TERM-001 | PARTIAL | terminal_widget.py; terminal_header.py; terminal_bridge.py; assets/terminal/index.html+bridge.js+xterm.js+addon-fit.js | wx_terminal.py; wx_terminal_webview.py | test_wx_terminal.py; test_wx_embedded_terminal.py; test_wx_terminal_webview.py; test_wx_terminal_parity_evidence.py — WebView/xterm.js chain partially proven; alternate screen and packaged WebView2 remain BLOCKED |
| GUI-TERM-002 | COVERED | main_window.py | wx_shell.py; wx_local_files.py; wx_remote_files_view.py; wx_editor_view.py | test_wx_term002.py; test_wx_terminal.py; test_wx_embedded_terminal.py |
| GUI-FILE-001 | COVERED | local_dir_panel.py | wx_local_files.py | test_wx_local_files.py |
| GUI-FILE-002 | COVERED | main_window.py | wx_shell.py; wx_editor_windows.py; wx_editor_view.py; wx_remote_files_view.py | test_wx_editor.py; test_wx_editor_window_parity.py; test_wx_remote_editor_flow.py; test_wx_editor_cross_view_actions.py |
| GUI-FILE-003 | COVERED | local_dir_panel.py; remote_dir_panel.py | wx_local_files.py; wx_remote_files_view.py; wx_transfer_workspace.py; wx_shell.py | test_wx_file_context_matrix.py; test_wx_file_keyboard_parity.py; test_wx_file_browser_tabs.py; test_wx_file_actions_lifecycle.py; test_wx_remote_move_undo.py; test_wx_file_transfer_integration.py; test_wx_transfer_conflict_ui.py; test_wx_transfer_ui_lifecycle.py; test_transfer_resume_semantics.py; test_wx_file_context_i18n.py; test_wx_file003_final_stress.py; test_wx_file003_navigation_stress.py; test_wx_file003_lifecycle_stress.py; test_wx_file003_transfer_stress.py |
| GUI-XFER-001 | COVERED | transfer_dialog.py | wx_transfer_workspace.py | test_wx_files_sync_compare.py; test_transfer_concurrency.py |
| GUI-XFER-002 | COVERED | ftp_widget.py | wx_transfer_workspace.py | test_wx_files_sync_compare.py; test_local_transfer_gate.py |
| GUI-JOBS-001 | COVERED | jobs_widget.py | wx_jobs.py | test_wx_jobs.py |
| GUI-JOBS-002 | COVERED | jobs_outputs_widget.py | wx_jobs.py | test_wx_jobs_files_outputs.py; test_jobs_outputs_scroll.py; test_wx_jobs.py; test_wx_jobs_behavior.py |
| GUI-JOBS-003 | COVERED | services/ | wx_jobs.py | test_job_history_dashboard.py |
| GUI-JOBS-004 | COVERED | walltime_suggestions.py | wx_jobs.py | test_walltime_suggestions.py |
| GUI-JOBS-005 | COVERED | services/selected_job_context.py | services/selected_job_context.py; wx_jobs.py | test_selected_job_context.py; test_wx_jobs_files_outputs.py; test_jobs_workspace_controllers.py |
| GUI-JOBS-006 | COVERED | jobs_widget.py | wx_jobs.py; jobs/job_list_controller.py | test_gui_verification.py; test_jobs_workspace_controllers.py |
| GUI-JOBS-007 | COVERED | jobs_outputs_widget.py | wx_jobs.py; services/output_channel_resolver.py; services/output_follower.py | test_output_channel_resolver.py; test_output_follower.py; test_wx_jobs_files_outputs.py |
| GUI-JOBS-009 | COVERED | jobs_outputs_widget.py | wx_jobs.py; wx_remote_files_view.py | test_wx_jobs_files_outputs.py; test_wx_file_browser_tabs_remote_tabs.py; test_wx_remote_file_actions_behavior.py |
| GUI-EDIT-001 | COVERED | editor_widget.py | wx_editor.py | test_wx_editor_tabs.py; test_wx_editor.py |
| GUI-EDIT-002 | COVERED | main_window.py | wx_shell.py; wx_editor_windows.py; wx_editor_view.py | test_wx_editor_tabs.py; test_wx_editor.py; test_wx_editor_window_parity.py; test_wx_remote_editor_flow.py; test_wx_term002.py |
| GUI-PLUGIN-001 | COVERED | plugin_manager_dialog.py | wx_plugins.py | test_wx_plugins.py |
| GUI-PLUGIN-002 | COVERED | ansys_lint_results_dialog.py | wx_ansys_view.py; wx_ansys.py | test_wx_ansys_view.py; test_wx_ansys.py |
| GUI-SET-001 | COVERED | retired Qt Settings dialog | wx_settings.py; wx_settings_view.py; wx_settings_preferences.py; wx_shortcut_editor.py; wx_shortcuts.py | test_wx_settings.py; test_wx_settings_preferences_native.py; test_wx_settings_speed_native.py; test_wx_shortcut_preferences.py; test_transfer_speed_test.py; test_transfer_speed_test_ssh_wire.py — global/profile preferences, speed-test lifecycle, file associations, Smart Open, Apply/Cancel, profile/plugin preservation, and editable persisted shortcuts with live shell accelerator refresh are exercised |
| GUI-LOG-001 | COVERED | logs_widget.py | wx_logs.py | test_wx_logs.py; test_wx_logs_groups.py |
| GUI-HELP-001 | COVERED | help_dialog.py | wx_help.py | test_wx_help.py |
| GUI-I18N-001 | PARTIAL | main_window.py | wx_shell.py; wx_connection.py; wx_connection_dialog.py | test_wx_connection_profiles.py; test_wx_i18n.py |
| GUI-A11Y-001 | PARTIAL | GUI_FEATURE_PARITY_BASELINE.md | wx_connection.py; wx_connection_dialog.py | test_wx_a11y.py; test_wx_connection_profiles.py |
