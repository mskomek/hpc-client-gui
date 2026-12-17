# Settings Reference

> Türkçe: [[Settings-Reference-TR]]

This page lists the current wx Settings and profile controls. Defaults shown are
the initial values in the v2 settings model; profile-specific values are saved
with the selected connection profile. The walkthrough screenshots show existing
VM preferences, including 16 seconds on Windows and 18 seconds on Ubuntu for the
Jobs & Outputs refresh interval; the code default is 15 seconds.

## Transfers and Files

| Control | Default | Effect |
|---|---:|---|
| Default transfer type | Auto | Selects Auto, Binary, or ASCII for GUI file transfers. |
| Remote directory listing cache | On | Reuses visited folder listings in memory; Clear removes the cache. |
| Verify transfers with SHA-256 | Off | Verifies completed transfers when enabled. |
| Show upload plan confirmation | On | Shows the upload plan before transfer. |
| Transfer parallelism (profile) | 1 | Number of parallel transfer channels; profile control range is 1–16. |
| File associations | None | Select an installed local program for opening a file extension; can be changed or cleared. |
| Smart Open choices | No saved per-extension override | Remembers whether an extension opens in the system program or editor; **Reset Smart Open** clears the overrides. |
| Keyboard shortcuts | Platform defaults | Change or reset an individual shortcut, or reset all shortcuts. |
| Transfer speed test size | 8 MiB | Offers 8, 32, or 100 MiB for a connected remote transfer test. |
| Default Home and Scratch paths (profile) | From the selected cluster template | Remote shortcuts; Reset restores the cluster defaults. |

## Jobs and outputs

| Control | Default | Effect |
|---|---:|---|
| Jobs and Outputs refresh interval | 15 seconds | Refresh interval, range 1–3600 seconds. |
| Live tracking warning interval | 60 seconds | Warning cadence; 0 disables the warning. |
| Pause live follow when minimized | On | Pauses output following while minimized. |
| Open follow windows minimized | On | Starts new follow windows minimized. |
| Automatically refresh squeue | On | Refreshes queued/running jobs. |
| Automatically refresh sacct | On | Refreshes accounting data. |
| Automatically refresh lssrv | Off | Refreshes cluster resource status. |
| After sbatch submission, follow | Outputs tab | Choices: none, Outputs tab, new split tabs, one combined window, or separate windows. |

## Connection and X11

| Control | Default | Effect |
|---|---:|---|
| SSH connection attempts | 5 | Global retry count; range 1–5. |
| SSH timeout (profile) | 0 / transport default | Profile control range 0–300 seconds; zero uses transport defaults. |
| Keepalive interval (profile) | 30 seconds | Zero disables keepalive; maximum 3600 seconds. |
| Enable X11 forwarding (profile) | Off | Enables X11 for that connection. |
| Trusted X11 (profile) | Off | Selects trusted forwarding; enable only for software that needs it. |
| When X11 is enabled, set up the built-in X server automatically | On | On Windows, starts a separately installed VcXsrv when detected. The guide may still say “Built in. Nothing to install.” |
| Close VcXsrv on exit | On | Closes the app-started X server when the app exits. |
| Close X11/SSH processes on exit | On | Closes helper processes started by the app. |
| Share clipboard with X11 | Off | Enables clipboard sharing with remote X programs; applies when the X server starts. |
| Allow external CLI access to remote commands | Off | In Menu → Settings → Connection and X11. Allows remote CLI operations using saved profiles; off by default for security. |
| Default CLI profile | None | Profile used when `--profile` is omitted; in Connection and X11. |

## CLI and graphics

| Control | Default | Effect |
|---|---:|---|
| Allow this connection to be used from the CLI (profile) | Off | Edit the connection profile to allow it to be selected for CLI remote operations. |
| Terminal graphics mode | Auto | Choices are Auto, Compatibility, and Accelerated; Reset returns to Auto. |

## Apply and reset

Use **Apply** to save settings. Profile controls are saved on the selected
connection. Shortcut preferences and local file associations are managed in
their respective controls. See [[CLI Guide|CLI-Guide]],
[[File Transfers|File-Transfers]], and [[X11 Forwarding|X11-Forwarding]].

## Walkthrough screenshots

### Windows

1. Main Menu exposes Settings and Check for Updates
   ![Main Menu exposes Settings and Check for Updates](assets/windows/55-main-menu.png)

2. Settings shows cache, jobs, file transfer and X11 defaults
   ![Settings shows cache, jobs, file transfer and X11 defaults](assets/windows/56-settings-general.png)

3. Settings shows CLI, graphics and path defaults
   ![Settings shows CLI, graphics and path defaults](assets/windows/57-settings-middle.png)

4. Settings shows keyboard shortcuts and SSH defaults
   ![Settings shows keyboard shortcuts and SSH defaults](assets/windows/58-settings-lower.png)

### Ubuntu (Linux)

1. Main menu Settings and Check for Updates
   ![Main menu Settings and Check for Updates](assets/linux/41-main-menu.png)

2. Settings general and Jobs & Outputs defaults
   ![Settings general and Jobs & Outputs defaults](assets/linux/42-settings-first.png)

3. Jobs, transfer, and X11 settings
   ![Jobs, transfer, and X11 settings](assets/linux/43-settings-middle.png)

4. X11 and terminal graphics settings
   ![X11 and terminal graphics settings](assets/linux/44-settings-x11.png)

5. Default paths and reset controls
   ![Default paths and reset controls](assets/linux/45-settings-lower.png)

6. Enable external CLI access and default profile
   ![Enable external CLI access and default profile](assets/linux/79-cli-settings-enable.png)
