# Building from Source

> Türkçe: [[Building-from-Source-TR]]

This page covers producing distributable artifacts. To simply *run* from
source, see [[Installation from source|Installation-From-Source]].

## Prerequisites

- A working source checkout with the development install
  (`pip install -e .[test]`).
- Windows for the Windows package.
- Docker for the Linux artifacts, which are built in a container image
  (`hpc-client-gui-linux-build:24.04` by default).

## Build both platforms from Windows

```powershell
.\scripts\build_release.ps1 -Version 2.0.1
```

To reuse only what is already cached and download nothing:

```powershell
.\scripts\build_release.ps1 -Version 2.0.1 -Offline
```

`-Offline` makes missing inputs an error rather than a download. If the Linux
build image, the AppImage tool, or the build virtual environment are not
already cached, the script fails instead of fetching them.

## Where build inputs and outputs live

- Cached build inputs: `.cache/release`.
- Release artifacts: one combined `dist/releases/v<version>` directory.

Existing cached inputs are not redownloaded unless they are missing.

## Windows packaging

`scripts/package_release.ps1` assembles the Windows onedir build into
`hpc-client-gui_windows_onedir.zip` inside the version directory and writes a
matching `.sha256` file next to it.

```powershell
.\scripts\package_release.ps1 -Version 2.0.1
```

### VcXsrv build input (Windows)

The Windows build workflow fetches VcXsrv before building the GUI; to fetch
the installer on its own:

```powershell
.\scripts\fetch_vcxsrv.ps1
```

The script downloads the pinned upstream installer
(`vcxsrv-64.21.1.16.1.installer.exe`, 42993397 bytes), verifies its size and
SHA-256 (`Get-FileHash`) before extracting anything, extracts it with 7-Zip,
prunes the files the embedded server does not need, and records the result
in `third_party/vcxsrv/VCXSRV_VERSION.txt`. A failed or tampered download
deletes the temporary file and stops the build instead of shipping a partial
bundle. The build extracts files into `third_party/vcxsrv/`; this directory is
git-ignored. This build workflow does not change the observed 2.0.1 release ZIP:
it contains the VcXsrv and PuTTY license texts, but not their executables.
7-Zip is required (`winget install --id 7zip.7zip`).

Every run re-verifies the installer and extracts a fresh copy. The verified
installer is cached at `.cache/vcxsrv/vcxsrv-64.21.1.16.1.installer.exe`; a
later run reuses the cache when it is still valid, so the 43 MB download
happens only once. Useful options: `-InstallerPath` (verify and extract an
already downloaded installer instead of downloading), `-CacheDir`,
`-Destination`, `-SevenZip`, and `-Offline` (never download: a missing or
invalid cache is an error naming the expected cache path).
`build_release.ps1 -Offline` passes `-Offline` through. Close any running
VcXsrv (and the packaged app) before rebuilding: a locked destination aborts
with a message telling you to close the app or VcXsrv and retry. If
PowerShell blocks the script, allow local scripts first
(`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`).

## Linux packaging

`scripts/release_linux.py` validates the Linux release inputs and produces the
Linux AppImage:

- `hpc-client-gui-<version>-x86_64.AppImage`

It validates before it packages: the AppImage `.desktop` entry must have a
`[Desktop Entry]` section with `Exec=` and `Name=` lines, the `AppRun` launcher
must exist and start with a shebang. A malformed input fails the build rather
than shipping bad metadata.

## Checksums

Every published artifact gets a matching `.sha256`. Verify before installing:

```bash
sha256sum -c hpc-client-gui-2.0.1-x86_64.AppImage.sha256
```

## See also

[[Release Process|Release-Process]] · [[Testing and CI|Testing-and-CI]] · [[Architecture|Architecture]]
