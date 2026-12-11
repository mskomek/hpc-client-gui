# Installation on Linux

> Türkçe: [[Installation-Linux-TR]]

Linux releases target **x86_64** and are published only as an AppImage. There is
no ARM64 build.

## Artifact names

For version 1.5.9 the release tooling produces:

- `hpc-client-gui-1.5.9-x86_64.AppImage`

Each artifact is published with a matching `.sha256` file.

## Verify the download

```bash
sha256sum -c hpc-client-gui-1.5.9-x86_64.AppImage.sha256
```

Do not install an artifact whose checksum does not verify.

## AppImage

```bash
chmod +x hpc-client-gui-1.5.9-x86_64.AppImage
./hpc-client-gui-1.5.9-x86_64.AppImage
```

The AppImage runs without installation.

Previous `.deb` and Flatpak installations are no longer updated by the
application. Download the AppImage and migrate manually; remove the old
package with your distribution's package manager when convenient. Your
application data remains in `~/.truba_slurm_gui`.

## wxWidgets system libraries

The application is a wxPython (wxWidgets) desktop program. Qt (PySide6)
platform libraries are not required: Qt is legacy-only and is not shipped in
the V2 production package. A startup failure is not expected to mention the Qt
`xcb` platform plugin; if the application fails at startup, see
[[Troubleshooting|Troubleshooting]].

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
