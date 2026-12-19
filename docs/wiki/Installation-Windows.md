# Installation on Windows

> Türkçe: [[Installation-Windows-TR]]

The recommended Windows install is the **portable ZIP**. Python is not required.
The release is for Windows x64 and contains the wxPython desktop app.

## Install

1. Open the
   [releases page](https://github.com/mskomek/hpc-client-gui/releases) and
   download the Windows ZIP for version 2.0.2.
2. Right-click the ZIP and choose **Extract All**. Extract to a folder you can
   write to, such as `C:\Users\<you>\Apps\HPC Client GUI`. The walkthrough used this
folder path with spaces.
3. Run `hpc-client-gui.exe` from the extracted folder.

Running the application directly from inside the ZIP viewer does not work
reliably — extract first.

## First run

Windows SmartScreen may identify the downloaded app as an unknown publisher.
First confirm the ZIP came from the official release and its SHA-256 matches;
then use **More info → Run anyway** if you trust that download. On first launch,
create a connection profile with your cluster hostname and username, then
connect. See [[Connecting and Profiles|Connecting-and-Profiles]].

Application data — configuration, the rotating log, and saved host keys — is
written to `~/.truba_slurm_gui` (that is,
`C:\Users\<you>\.truba_slurm_gui`). The directory name is legacy and is
retained for compatibility with existing installations.

## Optional X11 forwarding

X11 is only needed for remote graphical applications. The 2.0.2 Windows ZIP bundles VcXsrv and PuTTY `plink.exe`; nothing needs to be installed separately. Open the profile, tick **Enable X11 forwarding (for GUI apps)**, connect, then run `xclock &` in the terminal. If Windows Firewall asks about “VcXsrv windows xserver”, Cancel is fine, or allow private networks only; X11 traffic stays on this computer (`127.0.0.1`). See [[X11 Forwarding|X11-Forwarding]].

## Institutional environments

Firewall and antivirus policies may block the executable, the helper downloads,
or outbound SSH. In managed environments you may need approval from your IT
department before the application can connect.

## Command-line interface

The portable package exposes the same command-line interface as the source
install. See [[CLI Guide|CLI-Guide]].

## Next steps

[[Quick Start|Quick-Start]] · [[Upgrading and uninstalling|Upgrading-and-Uninstalling]] · [[Troubleshooting|Troubleshooting]]

## Walkthrough screenshots

### Windows

1. GitHub release page with expanded Assets list
   ![GitHub release page with expanded Assets list](assets/windows/01-release-assets.png)

2. Windows package downloaded from the release
   ![Windows package downloaded from the release](assets/windows/04-download-windows.png)

3. ZIP context menu offers Extract All
   ![ZIP context menu offers Extract All](assets/windows/08-extract-context-menu.png)

4. Choose extraction destination
   ![Choose extraction destination](assets/windows/09-extract-dialog.png)

5. Extracted application files in path with spaces
   ![Extracted application files in path with spaces](assets/windows/10-extracted-folder.png)

6. First start shows Windows SmartScreen protection
   ![First start shows Windows SmartScreen protection](assets/windows/11-first-launch.png)

7. SmartScreen More info exposes Run anyway
   ![SmartScreen More info exposes Run anyway](assets/windows/12-smartscreen-more-info.png)

8. Main window after the Welcome dialog
   ![Main window after the Welcome dialog](assets/windows/14-main-window.png)

### Ubuntu (Linux)

1. Official GitHub latest release page
   ![Official GitHub latest release page](assets/linux/100-release-latest-page.png)

2. Expanded release assets for Ubuntu AppImage
   ![Expanded release assets for Ubuntu AppImage](assets/linux/101-release-assets-list.png)

3. Applications folder contains AppImage and checksum
   ![Applications folder contains AppImage and checksum](assets/linux/120-applications-folder.png)

4. AppImage Properties shows Executable as Program enabled
   ![AppImage Properties shows Executable as Program enabled](assets/linux/119-appimage-properties-executable.png)

5. chmod and checksum verification succeed
   ![chmod and checksum verification succeed](assets/linux/123-checksum-verify-cli.png)

6. Ubuntu FUSE package status
   ![Ubuntu FUSE package status](assets/linux/124-libfuse-package-status.png)
