"""Windows self-update script generation."""

from __future__ import annotations

from pathlib import Path
from typing import Mapping

RELEASE_EXE_NAME = "hpc-client-gui.exe"

# English defaults for every text the update window shows. The application
# passes translated values (``updates.*`` in the i18n bundles); ``{done}`` and
# ``{total}`` are file counts, ``{current}``/``{new}`` versions, ``{log}`` the
# install log path.
DEFAULT_HELPER_TEXT: dict[str, str] = {
    "window_title": "Application Update",
    "title": "Updating HPC Client",
    "version_change": "Version {current} → {new}",
    "version_only": "Version {new}",
    "restart_note": "HPC Client restarts automatically when the update finishes.",
    "preparing": "Preparing update...",
    "waiting": "Waiting for application to close...",
    "extracting": "Extracting files ({done}/{total})",
    "backing_up": "Backing up the current version...",
    "installing": "Installing files ({done}/{total})",
    "verifying": "Verifying installation...",
    "starting": "Starting application...",
    "cleaning": "Cleaning up...",
    "complete": "Update complete.",
    "restoring": "Update failed. Restoring previous version...",
    "failed_title": "Update failed.",
    "failed_message": "The update failed and the previous version was restored.\n\nDetails: {log}",
}


def _powershell_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _count_format(text: str) -> str:
    """Turn ``{done}``/``{total}`` into a PowerShell ``-f`` format string."""
    return text.replace("{", "{{").replace("}", "}}").replace("{{done}}", "{0}").replace("{{total}}", "{1}")


def build_update_script(
    *,
    zip_path: Path,
    install_dir: Path,
    current_exe: Path,
    new_version: str,
    process_id: int,
    current_version: str = "",
    text: Mapping[str, str] | None = None,
    _literal=_powershell_literal,
    _release_exe_name: str = RELEASE_EXE_NAME,
) -> str:
    new_exe = install_dir / _release_exe_name
    staging_dir = zip_path.parent / "staging"
    backup_internal = zip_path.parent / "_internal.backup"
    backup_exe = zip_path.parent / "hpc-client-gui.exe.backup"
    install_log = zip_path.parent / "update-install.log"
    t = dict(DEFAULT_HELPER_TEXT)
    t.update({k: v for k, v in (text or {}).items() if k in t and isinstance(v, str) and v})
    if current_version and current_version != new_version:
        subtitle = t["version_change"].format(current=current_version, new=new_version)
    else:
        subtitle = t["version_only"].format(new=new_version)
    failed_message = t["failed_message"].format(log=str(install_log))

    def lit(key: str) -> str:
        return _literal(t[key])

    return f"""$ErrorActionPreference = "Stop"
$oldPid = {process_id}
$zipPath = {_literal(str(zip_path))}
$installDir = {_literal(str(install_dir))}
$stagingDir = {_literal(str(staging_dir))}
$backupInternal = {_literal(str(backup_internal))}
$backupExe = {_literal(str(backup_exe))}
$installLog = {_literal(str(install_log))}
$currentExe = {_literal(str(current_exe))}
$newExe = {_literal(str(new_exe))}

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.Windows.Forms.Application]::EnableVisualStyles()
$textPreparing = {lit("preparing")}
$textWaiting = {lit("waiting")}
$textExtracting = {_literal(_count_format(t["extracting"]))}
$textBackingUp = {lit("backing_up")}
$textInstalling = {_literal(_count_format(t["installing"]))}
$textVerifying = {lit("verifying")}
$textStarting = {lit("starting")}
$textCleaning = {lit("cleaning")}
$textComplete = {lit("complete")}
$textRestoring = {lit("restoring")}

function New-UiColor([string]$Hex) {{ [System.Drawing.ColorTranslator]::FromHtml($Hex) }}
$form = New-Object System.Windows.Forms.Form
$form.Text = {lit("window_title")}
$form.FormBorderStyle = [System.Windows.Forms.FormBorderStyle]::None
$form.StartPosition = [System.Windows.Forms.FormStartPosition]::CenterScreen
$form.ShowInTaskbar = $true
$form.TopMost = $true
$form.BackColor = New-UiColor "#ffffff"
$form.ClientSize = New-Object System.Drawing.Size(520,214)
$form.Font = New-Object System.Drawing.Font("Segoe UI",9)
$appIcon = $null
try {{ $appIcon = [System.Drawing.Icon]::ExtractAssociatedIcon($currentExe) }} catch {{ $appIcon = $null }}
if ($appIcon) {{ $form.Icon = $appIcon }}
$form.Add_Paint({{
    param($control, $paintArgs)
    $pen = New-Object System.Drawing.Pen (New-UiColor "#d0d7de")
    $paintArgs.Graphics.DrawRectangle($pen, 0, 0, $control.ClientSize.Width - 1, $control.ClientSize.Height - 1)
    $pen.Dispose()
}})
$accent = New-Object System.Windows.Forms.Panel
$accent.BackColor = New-UiColor "#2563eb"
$accent.SetBounds(0,0,520,4)
$iconBox = New-Object System.Windows.Forms.PictureBox
$iconBox.SizeMode = [System.Windows.Forms.PictureBoxSizeMode]::Zoom
$iconBox.SetBounds(28,30,40,40)
if ($appIcon) {{ $iconBox.Image = $appIcon.ToBitmap() }}
$title = New-Object System.Windows.Forms.Label
$title.Text = {lit("title")}
$title.Font = New-Object System.Drawing.Font("Segoe UI Semibold",14)
$title.ForeColor = New-UiColor "#111827"
$title.AutoEllipsis = $true
$title.SetBounds(82,26,410,30)
$subtitle = New-Object System.Windows.Forms.Label
$subtitle.Text = {_literal(subtitle)}
$subtitle.Font = New-Object System.Drawing.Font("Segoe UI",10)
$subtitle.ForeColor = New-UiColor "#6b7280"
$subtitle.SetBounds(83,56,410,22)
$statusLabel = New-Object System.Windows.Forms.Label
$statusLabel.Font = New-Object System.Drawing.Font("Segoe UI",9.5)
$statusLabel.ForeColor = New-UiColor "#374151"
$statusLabel.AutoEllipsis = $true
$statusLabel.TextAlign = [System.Drawing.ContentAlignment]::MiddleLeft
$statusLabel.SetBounds(28,104,390,22)
$percentLabel = New-Object System.Windows.Forms.Label
$percentLabel.Font = New-Object System.Drawing.Font("Segoe UI Semibold",9.5)
$percentLabel.ForeColor = New-UiColor "#111827"
$percentLabel.TextAlign = [System.Drawing.ContentAlignment]::MiddleRight
$percentLabel.SetBounds(418,104,74,22)
$progressBar = New-Object System.Windows.Forms.ProgressBar
$progressBar.Minimum = 0
$progressBar.Maximum = 100
$progressBar.Style = [System.Windows.Forms.ProgressBarStyle]::Continuous
$progressBar.SetBounds(28,132,464,10)
$noteLabel = New-Object System.Windows.Forms.Label
$noteLabel.Text = {lit("restart_note")}
$noteLabel.Font = New-Object System.Drawing.Font("Segoe UI",8.5)
$noteLabel.ForeColor = New-UiColor "#9ca3af"
$noteLabel.SetBounds(28,160,464,36)
$form.Controls.AddRange(@($accent,$iconBox,$title,$subtitle,$statusLabel,$percentLabel,$progressBar,$noteLabel))
$script:lastProgress = 0
function Set-UpdateProgress([int]$Value, [string]$Status) {{
    $Value = [Math]::Max($script:lastProgress, [Math]::Min(100, $Value))
    $script:lastProgress = $Value
    if ($statusLabel.Text -ne $Status) {{ $statusLabel.Text = $Status }}
    $progressBar.Value = $Value
    $percentLabel.Text = "$Value%"
    [System.Windows.Forms.Application]::DoEvents()
}}
$form.Show()
Set-UpdateProgress 0 $textPreparing

function Write-UpdateLog([string]$Message) {{
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Add-Content -LiteralPath $installLog -Value "$timestamp $Message" -Encoding utf8
}}

Write-UpdateLog "Updater started"
Write-UpdateLog "Waiting for PID $oldPid"
Set-UpdateProgress 2 $textWaiting
Wait-Process -Id $oldPid -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 500

try {{
    if (Test-Path -LiteralPath $stagingDir) {{
        Remove-Item -LiteralPath $stagingDir -Recurse -Force
    }}
    New-Item -ItemType Directory -Path $stagingDir -Force | Out-Null
    Write-UpdateLog "Extraction started"
    $archive = [System.IO.Compression.ZipFile]::OpenRead($zipPath)
    $extractTotal = [Math]::Max(1, ($archive.Entries | Measure-Object -Property Length -Sum).Sum)
    $extractDone = 0L
    $extractFiles = [Math]::Max(1, @($archive.Entries | Where-Object {{ -not [string]::IsNullOrEmpty($_.Name) }}).Count)
    $extractIndex = 0
    $stagingRoot = [System.IO.Path]::GetFullPath($stagingDir + [System.IO.Path]::DirectorySeparatorChar)
    foreach ($entry in $archive.Entries) {{
        $target = [System.IO.Path]::GetFullPath((Join-Path $stagingDir $entry.FullName))
        if (-not $target.StartsWith($stagingRoot, [System.StringComparison]::OrdinalIgnoreCase)) {{
            throw "Unsafe archive path"
        }}
        if ([string]::IsNullOrEmpty($entry.Name)) {{
            New-Item -ItemType Directory -Path $target -Force | Out-Null
            continue
        }}
        New-Item -ItemType Directory -Path ([System.IO.Path]::GetDirectoryName($target)) -Force | Out-Null
        $extractIndex += 1
        $extractStatus = $textExtracting -f $extractIndex, $extractFiles
        $input = $entry.Open()
        $output = [System.IO.File]::Create($target)
        try {{
            $buffer = New-Object byte[] (1024 * 1024)
            while (($read = $input.Read($buffer, 0, $buffer.Length)) -gt 0) {{
                $output.Write($buffer, 0, $read)
                $extractDone += $read
                $value = 5 + [int](30 * $extractDone / $extractTotal)
                Set-UpdateProgress $value $extractStatus
            }}
        }} finally {{ $output.Dispose(); $input.Dispose() }}
    }}
    $archive.Dispose()
    Write-UpdateLog "Extraction completed"

    $internalDir = Join-Path $installDir "_internal"
    Set-UpdateProgress 36 $textBackingUp
    if (Test-Path -LiteralPath $backupInternal) {{
        Remove-Item -LiteralPath $backupInternal -Recurse -Force
    }}
    if (Test-Path -LiteralPath $internalDir) {{
        Move-Item -LiteralPath $internalDir -Destination $backupInternal
    }}
    if (Test-Path -LiteralPath $backupExe) {{
        Remove-Item -LiteralPath $backupExe -Force
    }}
    if (Test-Path -LiteralPath $currentExe) {{
        Copy-Item -LiteralPath $currentExe -Destination $backupExe -Force
    }}
    Write-UpdateLog "Backup completed"

    Write-UpdateLog "Copy started"
    $files = @(Get-ChildItem -LiteralPath $stagingDir -Recurse -File)
    $copyTotal = [Math]::Max(1, ($files | Measure-Object -Property Length -Sum).Sum)
    $copyDone = 0L
    $copyIndex = 0
    foreach ($file in $files) {{
        $relative = $file.FullName.Substring($stagingRoot.Length)
        $copyIndex += 1
        $copyStatus = $textInstalling -f $copyIndex, $files.Count
        $target = Join-Path $installDir $relative
        New-Item -ItemType Directory -Path ([System.IO.Path]::GetDirectoryName($target)) -Force | Out-Null
        $input = [System.IO.File]::OpenRead($file.FullName)
        $output = [System.IO.File]::Create($target)
        try {{
            $buffer = New-Object byte[] (1024 * 1024)
            while (($read = $input.Read($buffer, 0, $buffer.Length)) -gt 0) {{
                $output.Write($buffer, 0, $read)
                $copyDone += $read
                $value = 45 + [int](50 * $copyDone / $copyTotal)
                Set-UpdateProgress $value $copyStatus
            }}
        }} finally {{ $output.Dispose(); $input.Dispose() }}
    }}
    Write-UpdateLog "Copy completed"
    Set-UpdateProgress 96 $textVerifying
    if (-not (Test-Path -LiteralPath $newExe)) {{
        throw "Updated executable not found: $newExe"
    }}

    Set-UpdateProgress 98 $textStarting
    Write-UpdateLog "Launch attempted"
    $newProcess = Start-Process -FilePath $newExe -WorkingDirectory $installDir -PassThru
    Start-Sleep -Seconds 5
    $newProcess.Refresh()
    if ($newProcess.HasExited -and $newProcess.ExitCode -ne 0) {{
        throw "Updated application exited with code $($newProcess.ExitCode)"
    }}
    Write-UpdateLog "New process healthy"

    Set-UpdateProgress 99 $textCleaning
    if (($currentExe -ne $newExe) -and (Test-Path -LiteralPath $currentExe)) {{
        Remove-Item -LiteralPath $currentExe -Force
    }}
    if (Test-Path -LiteralPath $backupInternal) {{
        Remove-Item -LiteralPath $backupInternal -Recurse -Force
    }}
    if (Test-Path -LiteralPath $backupExe) {{
        Remove-Item -LiteralPath $backupExe -Force
    }}
    Set-UpdateProgress 100 $textComplete
    Write-UpdateLog "Update to v{new_version} completed"
    Start-Sleep -Milliseconds 500
    $form.Close()
}} catch {{
    Write-UpdateLog "Update failed: $($_.Exception.Message)"
    $statusLabel.ForeColor = New-UiColor "#b91c1c"
    $statusLabel.Text = $textRestoring
    [System.Windows.Forms.Application]::DoEvents()
    Write-UpdateLog "Rollback started"
    $internalDir = Join-Path $installDir "_internal"
    if (Test-Path -LiteralPath $internalDir) {{
        Remove-Item -LiteralPath $internalDir -Recurse -Force
    }}
    if (Test-Path -LiteralPath $backupInternal) {{
        Move-Item -LiteralPath $backupInternal -Destination $internalDir
    }}
    if (($newExe -ne $currentExe) -and (Test-Path -LiteralPath $newExe)) {{
        Remove-Item -LiteralPath $newExe -Force
    }}
    if (Test-Path -LiteralPath $backupExe) {{
        Copy-Item -LiteralPath $backupExe -Destination $currentExe -Force
        Remove-Item -LiteralPath $backupExe -Force
    }}
    if (Test-Path -LiteralPath $currentExe) {{
        Start-Process -FilePath $currentExe -WorkingDirectory $installDir
    }}
    Write-UpdateLog "Rollback completed; previous application restarted"
    [System.Windows.Forms.MessageBox]::Show(
        {_literal(failed_message)},
        {lit("failed_title")},
        [System.Windows.Forms.MessageBoxButtons]::OK,
        [System.Windows.Forms.MessageBoxIcon]::Error
    ) | Out-Null
    $form.Close()
    exit 1
}}
"""


# Update-window text keys (``updates.*``) for the Windows install helper.
_WINDOWS_HELPER_KEYS = {
    "window_title": "helper_title",
    "title": "installing_title",
    "version_change": "helper_version_change",
    "version_only": "helper_version_only",
    "restart_note": "helper_restart_note",
    "preparing": "helper_preparing",
    "waiting": "helper_waiting",
    "extracting": "helper_extracting_count",
    "backing_up": "helper_backing_up",
    "installing": "helper_installing_count",
    "verifying": "helper_verifying_installation",
    "starting": "helper_starting",
    "cleaning": "helper_cleaning_up",
    "complete": "helper_complete",
    "restoring": "helper_failed_restoring",
    "failed_title": "helper_failed",
    "failed_message": "helper_rollback_message",
}


def _windows_helper_text() -> dict[str, str]:
    """Translated update-window text in the application's language."""
    try:
        from hpc_gui.core.i18n import tr
    except Exception:
        return {}
    text: dict[str, str] = {}
    for name, key in _WINDOWS_HELPER_KEYS.items():
        try:
            value = tr(f"updates.{key}", "")
        except Exception:
            value = ""
        if value:
            text[name] = value
    return text
