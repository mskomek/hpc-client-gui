# Installation on Linux

> Türkçe: [[Installation-Linux-TR]]

Linux releases target **x86_64** and are published only as an AppImage. There is
no ARM64 build. The application is a wxPython (wxWidgets) desktop program; Qt
(PySide6) platform libraries are not required.

## Artifact names

For version 2.0.1 the release tooling produces:

- `hpc-client-gui-2.0.1-x86_64.AppImage`

Each artifact is published with a matching `.sha256` file.

## Verify the download

```bash
sha256sum -c hpc-client-gui-2.0.1-x86_64.AppImage.sha256
```

Do not install an artifact whose checksum does not verify.

## AppImage

```bash
chmod +x hpc-client-gui-2.0.1-x86_64.AppImage
./hpc-client-gui-2.0.1-x86_64.AppImage
```

The AppImage runs without installation. In the walkthrough it was stored at
`~/Applications/hpc-client-gui-2.0.1-x86_64.AppImage`, with its `.sha256` file
next to it. On Ubuntu 24.04, check for the FUSE 2
runtime before launching: `dpkg-query -W libfuse2t64`. If it is missing, install
it with `sudo apt install libfuse2t64`. Make the AppImage executable before
starting it. If GNOME asks to unlock its login keyring, you may choose **Cancel**;
that leaves the keyring locked for this session and does not enter or change a
password. A key-file connection can still proceed.

Previous `.deb` and Flatpak installations are no longer updated by the
application. Download the AppImage and migrate manually; remove the old
package with your distribution's package manager. A writable AppImage can
install verified updates in-app; if its directory is not writable, update by
downloading a new AppImage. User data remains in `~/.truba_slurm_gui`.

## X11 forwarding on Linux

X11 forwarding on Linux uses the **system OpenSSH client** (`ssh -X/-Y`). It
does not use the Windows plink/VcXsrv path, and no helper is downloaded.
Confirm the client is installed and that `DISPLAY` is set in your session
before launching remote graphical applications. Details:
[[X11 Forwarding|X11-Forwarding]].

## Application data

Configuration, the rotating log, and saved host keys live in
`~/.truba_slurm_gui`. The directory name is legacy and is retained for
compatibility with existing installations.

## Next steps

[[Quick Start|Quick-Start]] · [[Installation from source|Installation-From-Source]] · [[Upgrading and uninstalling|Upgrading-and-Uninstalling]]

## Walkthrough screenshots

### Windows

1. Windows package downloaded from the release
   ![Windows package downloaded from the release](assets/windows/04-download-windows.png)

2. PowerShell SHA-256 check matches the release sidecar
   ![PowerShell SHA-256 check matches the release sidecar](assets/windows/06-checksum-evidence.png)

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
