# V2 Release Status — 2.0.0

- **Status date:** 2026-12-16 (Europe/Istanbul)
- **Application version:** `2.0.0`
- **Branch:** `develop`
- **Candidate build:** `release.yml` run [49777211993](https://github.com/mskomek/hpc-client-gui/actions/runs/49777211993) on commit `b56adee319df77b98d82e40518e2b633346bd67f`
- **Package-input fingerprint:** `a8f4c93d3945f5766975e25b38bfb93cd1068bc672695e9632e6dd8adf78bd45`
- **GitHub Release:** not created

## Candidate build

All build jobs passed, including AppImage compatibility checks on Ubuntu,
Fedora, and openSUSE. The macOS arm64 job passed on rerun after a transient
`hdiutil` error.

Package SHA-256 hashes:

- Windows onedir zip: `c26a6c38ee8602b0bf6a7888a35108a89a9cd28eee52fc21f60b9cbf3e77b8b2`
- Linux AppImage: `ec039bf02bcc23f4f78d90dbe59abbe7d3ae09d49dfbb148b7d2d460fd180bac`
- macOS arm64 DMG: `ce64922715db0d27e8434f7abf846adef4df2a7b9e33bf11ab3bd5abf3af7774`
- macOS x86_64 DMG: `b4127f1f8e5af852357392b53f9a1c2aaf04fa9fa3fd41e0d9f32c5da922b047`

## Manual acceptance

M01–M10 scenario definitions are in
[`V2_MANUAL_ACCEPTANCE_M01_M10.md`](V2_MANUAL_ACCEPTANCE_M01_M10.md). The
evidence recorder is [`record_manual_acceptance.py`](../../scripts/record_manual_acceptance.py).
PR [#85](https://github.com/mskomek/hpc-client-gui/pull/85), which adds the
manual-evidence producer, was merged into `main`.

An earlier candidate at `7352c5ad` failed M05 with a local Back/Forward error
and showed an empty remote pane after reconnect. Both issues were fixed in
`b56adee3`, along with `&` rendering in Settings labels, POSIX remote paths in
the conflict dialog location row, and the download folder picker defaulting to
the current local folder.

- **Windows:** M01–M10 PASS on the exact Windows package, using the Windows11
  Hyper-V VM against the owner's local Slurm test VM. The run was executed by
  the AI assistant under the release owner's explicit authorization; the
  record's `tester_id` states this.
- **Linux: pending** — AppImage acceptance is in progress in the Ubuntu-Test VM.
- **macOS:** unsigned. Both DMGs are covered by
  [`MACOS_UNSIGNED_GUI_WAIVERS.json`](../../release-acceptance/v2.0.0/manual-evidence/MACOS_UNSIGNED_GUI_WAIVERS.json).

## Known issues

These are minor issues and are not release blockers:

1. The conflict dialog intro sentence still shows the remote folder with
   backslashes; the location row is correct.
2. Dropping files onto a remote folder row uploads into the current folder,
   not into that folder.
3. A job persisted as RUNNING from an earlier session stays RUNNING after
   restart when Slurm accounting is disabled (`sacct` unavailable).
4. Closing the app during a transfer gives no confirmation and leaves a
   `.part` file.
5. The trusted executable lint tool `org.hpcclient.ansyslint` is not published
   in the official registry; M07 used ANSYS Fluent Tools 0.3.0 lint.

**Current state: CANDIDATE BUILT / WINDOWS ACCEPTED / LINUX ACCEPTANCE PENDING.**
No tag or GitHub Release has been created.
