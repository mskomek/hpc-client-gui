# Release History

> Türkçe: [[Release-History-TR]]

The changelog is canonical and lives in the repository:

- [`src/hpc_gui/docs/CHANGELOG.md`](https://github.com/mskomek/hpc-client-gui/blob/main/src/hpc_gui/docs/CHANGELOG.md)

Published artifacts and their release notes are on the
[releases page](https://github.com/mskomek/hpc-client-gui/releases). The
current version is **2.0.2**.

## v2.0.2

- Fixed forwarded X11 windows closing about five seconds after opening.
- Windows release ZIPs now include VcXsrv and PuTTY `plink.exe`, so Windows X11 needs no separate installation. The first Windows Firewall prompt for “VcXsrv windows xserver” can be cancelled or limited to private networks; X11 stays on `127.0.0.1`.
- Fixed Help Center search in packaged builds and the error shown when closing the update window.

## v2.0.1 — 2026-12-17

- Fixed a Windows relaunch loop after in-app updates when the application folder
  path contains spaces.
- The Windows update window now shows the version change, file-count progress,
  restart note, and localized failure/rollback messages.

## v2.0.0 — 2026-12-17

- Introduced the wxPython desktop runtime and Windows in-app update flow.
- Improved job output tracking, final job status detection, file browsing, and
  script-editor tab behavior.
- Published Linux as x86_64 AppImage only; Linux `.deb` and Flatpak release and
  automatic-update support ended.
- Improved password prompting and keyboard-interactive SSH authentication.
- Added plugin compatibility and integrity validation improvements.

See the canonical changelog for the full list of fixes and changes.

## Two dates worth knowing

- **v1.2.0** changed the license from MIT to PolyForm Noncommercial 1.0.0. The
  MIT grant is not revoked for copies of earlier releases that were already
  distributed. See [[Licensing and Commercial Use|Licensing-and-Commercial-Use]].
- Earlier Linux release lines included AppImage and `.deb` artifacts. V2
  publishes only AppImage; Linux distribution compatibility checks remain in
  scope. See [[Installation on Linux|Installation-Linux]].

## In-application changelog

The application shows the changelog for the version you are running from the
help surface, so you do not need to visit GitHub to see what changed.

## See also

[[Release Process|Release-Process]] · [[Upgrading and Uninstalling|Upgrading-and-Uninstalling]]
