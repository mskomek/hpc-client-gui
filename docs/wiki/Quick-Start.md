# Quick Start

> Türkçe: [[Quick-Start-TR]]

This guide takes you from the 2.0.2 download to submitting a Slurm job. You
need an account on a Slurm cluster, its hostname, username, and the
authentication method required by your site.

## 1. Download and start

- Windows: download `hpc-client-gui_windows_onedir.zip`, extract the complete
  archive to a writable folder, and run `hpc-client-gui.exe` inside it.
- Linux x86_64: download `hpc-client-gui-2.0.2-x86_64.AppImage`, verify its
  `.sha256` sidecar, make it executable, and run it.
- macOS: download the `arm64` DMG for Apple Silicon or `x86_64` DMG for Intel,
  verify its sidecar, copy the app to Applications, and open it. These DMGs are
  unsigned and not notarized; see the macOS installation page for Gatekeeper.

Verify downloads using [[Downloads and Verification|Downloads-and-Verification]].

## 2. Create a profile and connect

Create a connection profile with the cluster host, SSH port, and account name.
Select a private key or password as your site requires. On first connection,
inspect the host-key fingerprint and trust it only if it matches information
from the cluster administrator. See [[Connecting and Profiles|Connecting-and-Profiles]].

## 3. Upload the script and inputs

Open **Files**, navigate to a directory allowed by your cluster, and upload the
job script and input data. Auto transfer mode converts recognized UTF-8 text
files between local and remote line endings; choose Binary when bytes and
checksums must remain identical. See [[File Transfers|File-Transfers]].

## 4. Prepare a batch script

Create `job.sh` locally or on the remote side. Adapt resource requests to your
site's policy; this generic example is not a cluster allocation guarantee:

```bash
#!/bin/bash
#SBATCH --job-name=first
#SBATCH --time=00:10:00
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
echo "hello from $(hostname)"
```

Upload the file if needed, then submit it from the Jobs view or a terminal with
`sbatch job.sh`. See [[Slurm Jobs|Slurm-Jobs]] and
[[Job Script Templates|Job-Script-Templates]].

## 5. Follow the job

Refresh the queue and open the job's output view to monitor stdout and stderr.
The cluster controls when the job starts and where its output is written. See
[[Job Outputs|Job-Outputs]].

## Need remote graphical windows?

On Windows 2.0.2, tick **Enable X11 forwarding (for GUI apps)** in the profile, connect, and run `xclock &`; nothing needs a separate install. If Firewall asks about “VcXsrv windows xserver”, Cancel or allowing private networks only is fine. Linux needs a local X session and `xauth`; macOS needs XQuartz. See [[X11 Forwarding|X11-Forwarding]].

## If something fails

Read the in-app error and log, then follow [[Troubleshooting|Troubleshooting]].
Diagnostics and log locations are in [[Logs and Diagnostics|Logs-and-Diagnostics]].

## Walkthrough screenshots

### Windows

1. GitHub release page with expanded Assets list
   ![GitHub release page with expanded Assets list](assets/windows/01-release-assets.png)

2. Windows package downloaded from the release
   ![Windows package downloaded from the release](assets/windows/04-download-windows.png)

3. PowerShell SHA-256 check matches the release sidecar
   ![PowerShell SHA-256 check matches the release sidecar](assets/windows/06-checksum-evidence.png)

4. English quick-start welcome and main window
   ![English quick-start welcome and main window](assets/windows/13-first-run.png)

5. New profile form shows required host and optional fields
   ![New profile form shows required host and optional fields](assets/windows/15-profile-dialog.png)

6. New profile with host, user, port and key-file path filled
   ![New profile with host, user, port and key-file path filled](assets/windows/17-profile-filled.png)

7. Connected terminal shows the lab host
   ![Connected terminal shows the lab host](assets/windows/19-connect-result.png)

8. Upload plan targets the project directory
   ![Upload plan targets the project directory](assets/windows/28-upload-file-completed.png)

9. Remote file context menu offers Submit with sbatch
   ![Remote file context menu offers Submit with sbatch](assets/windows/35-submit-menu.png)

10. Job 19 reaches COMPLETED
   ![Job 19 reaches COMPLETED](assets/windows/38-jobs-completed.png)

11. Output viewer shows completed job output
   ![Output viewer shows completed job output](assets/windows/40-job-output.png)

### Ubuntu (Linux)

1. Official GitHub latest release page
   ![Official GitHub latest release page](assets/linux/100-release-latest-page.png)

2. Expanded release assets for Ubuntu AppImage
   ![Expanded release assets for Ubuntu AppImage](assets/linux/101-release-assets-list.png)

3. chmod and checksum verification succeed
   ![chmod and checksum verification succeed](assets/linux/123-checksum-verify-cli.png)

4. AppImage Properties shows Executable as Program enabled
   ![AppImage Properties shows Executable as Program enabled](assets/linux/119-appimage-properties-executable.png)

5. First-run quick start welcome
   ![First-run quick start welcome](assets/linux/01-first-run-welcome.png)

6. Add Connection profile form and default port
   ![Add Connection profile form and default port](assets/linux/03-add-connection-dialog.png)

7. Save and connect result for example host
   ![Save and connect result for example host](assets/linux/10-profile-connection-result.png)

8. Local upload file and folder ready
   ![Local upload file and folder ready](assets/linux/47-transfer-local-files.png)

9. Submit batch job confirmation
   ![Submit batch job confirmation](assets/linux/17-submit-job-dialog.png)

10. Completed job in Jobs list
   ![Completed job in Jobs list](assets/linux/19-jobs-list-results.png)

11. Finished job output in Outputs view
   ![Finished job output in Outputs view](assets/linux/21-output-view.png)
