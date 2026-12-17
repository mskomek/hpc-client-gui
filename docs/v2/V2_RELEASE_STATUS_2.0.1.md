# V2 Release Status — 2.0.1

- **Status date:** 2026-12-17 (Europe/Istanbul)
- **Application version:** `2.0.1`
- **Branch:** `develop`
- **Released build:** commit `b8bcbc07`, `release.yml` run
  [50082212302](https://github.com/mskomek/hpc-client-gui/actions/runs/50082212302),
  built with `macos_mode=unsigned`
- **Acceptance run:** [50101015142](https://github.com/mskomek/hpc-client-gui/actions/runs/50101015142)
  (manual evidence bundle run 50100441763, evidence merged in PR
  [#89](https://github.com/mskomek/hpc-client-gui/pull/89))
- **Publish run:** [50101373717](https://github.com/mskomek/hpc-client-gui/actions/runs/50101373717)
  (one Windows wx GUI preflight test failed on timing in the first attempt and
  passed on the rerun of the failed jobs)
- **GitHub Release:** [v2.0.1](https://github.com/mskomek/hpc-client-gui/releases/tag/v2.0.1),
  tag `v2.0.1` at `b8bcbc07`

Published package SHA-256 hashes (identical to the accepted candidate files):

- Windows onedir zip: `b0f00651ac83cfa98de066ddec82ef9e8193f2ddae650baf23e4c45f1660aacc`
- Linux AppImage: `fdac45262cf0918c8bcebe2adbaaeadff4fa48a365440e1d7a6c503d33ef702a`
- macOS arm64 DMG: `c0d13c4d1c09ccf77d52556d92b45891509ae53d903f39fa7bb5901e862c80d9`
- macOS x86_64 DMG: `59b044f15fb6934b3194617a19a0d77b8675905c3fdf9e0cdaaa54c626e137b3`

## Changes since 2.0.0

- Fixes the Windows relaunch loop after an update when the application folder
  path contains spaces (the hidden COMSPEC shim now reads the raw command line).
- New, translated Windows update window with version change, file-count
  progress and a localized failure message.

## Acceptance notes

- M01–M10 and all seven manual checks passed on Windows and Linux; macOS ships
  unsigned with GUI waivers, as for 2.0.0.
- Linux M04 and M05 were run twice. The first M04 used a CRLF test file; the
  default Auto transfer mode stores `.txt` files with LF on a Linux host by
  design, so the hashes differed. The first M05 drag attempts did not start a
  drag because of the automation technique. Both passed on the rerun with the
  same package; the first-run evidence is kept under `superseded-run1/`.
