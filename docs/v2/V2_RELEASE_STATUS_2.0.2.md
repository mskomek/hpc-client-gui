# V2 Release Status — 2.0.2

- **Status date:** 2026-12-19 (Europe/Istanbul)
- **Application version:** `2.0.2`
- **Branch:** `develop`
- **Released build:** commit `9403b53e`, `release.yml` run
  [50486106272](https://github.com/mskomek/hpc-client-gui/actions/runs/50486106272),
  built with `macos_mode=unsigned`
- **Acceptance run:** [50506698097](https://github.com/mskomek/hpc-client-gui/actions/runs/50506698097)
  (manual evidence bundle run 50506525465, evidence merged in PR
  [#92](https://github.com/mskomek/hpc-client-gui/pull/92))
- **Publish run:** [50506795583](https://github.com/mskomek/hpc-client-gui/actions/runs/50506795583)
  (one Windows wx GUI preflight test failed on timing in the first attempt and
  passed on the rerun of the failed jobs)
- **GitHub Release:** [v2.0.2](https://github.com/mskomek/hpc-client-gui/releases/tag/v2.0.2),
  tag `v2.0.2` at `9403b53e`

Published package SHA-256 hashes (identical to the accepted candidate files):

- Windows onedir zip: `985889baddb6da16f1da8c0e2d074163ed0a403db1fde5ed83b827e81a245275`
- Linux AppImage: `7c041c03dc41202e3b4f5247b1f43ded1729e2d9dd930cf76d9b6de3ce425874`
- macOS arm64 DMG: `c6c5e5e752502a5c28dc143039e36760125c6d6c169fbbe448015c20deb79c3b`
- macOS x86_64 DMG: `07fe72a1307cdffe5c608a8899ab93b6ca0783352d790f35a73a782e1e9859db`

## Changes since 2.0.1

- X11 programs no longer close about five seconds after they open ("X connection
  ... broken"). The X11 bridge waited for one direction with a 5-second join
  timeout and then closed the channel; it now stays up until either side closes.
  The defect was present in 2.0.0 and 2.0.1 on every platform.
- The Windows package bundles VcXsrv (`_internal\third_party\vcxsrv`) and PuTTY
  `plink.exe` (`_internal\third_party\putty`), pinned by SHA-256; X11 on Windows
  needs no separate install. The spec drops the stray top-level `vcxsrv.exe` that
  PyInstaller's dependency analysis copied, and the package-content check rejects it.
- The release source-identity check treats the pinned, hash-verified helper
  downloads as build inputs rather than uncommitted source drift.
- Help Center search works in packaged builds (the pointer-interaction contract
  ships inside the package).
- Closing the update window no longer raises a wx `EndModal` assertion.

## Acceptance notes

- M01–M10 and all seven manual checks passed on Windows and Linux; macOS ships
  unsigned with GUI waivers, as for 2.0.0 and 2.0.1.
- An extra X11 check ran on both platforms: restricted X11, `xclock &` still open
  after 30 seconds with no broken-connection message. On Windows the running X
  server was the bundled `_internal\third_party\vcxsrv\vcxsrv.exe`. One Windows
  attempt made while the first-start Windows Firewall prompt for VcXsrv was still
  open failed with an X cookie error; after the prompt was cancelled it worked.
- Windows needed three attempts because of the lab, not the app: the VM desktop
  session was disconnected (no input) in the first attempt, and the agent then
  drove the app with raw Win32 messages, which re-entered the connection-profile
  dialog and raised "wrapped C/C++ object of type Dialog has been deleted"; a real
  user cannot click behind a modal dialog. The second attempt resumed the old
  agent session by mistake. Only the third, real-input run is recorded.
- Windows M04: the original and downloaded files have the same hash; the remote
  copy is LF because Auto transfer mode stores text with LF on a Linux host.
  Windows M05 was completed with a follow-up (new-file local→remote drag, context
  menus on selected and unselected rows, divider move), recorded as `M05-b-*`.
- Linux M05: the first drags did not start (automation technique); the M05-only
  re-run passed and is recorded as `M05-rerun-*`.

## Follow-ups

- The Windows startup log line `vcxsrv_exists` checks only installed VcXsrv and
  reports `False` for the bundled copy; X11 itself uses the bundled copy.
