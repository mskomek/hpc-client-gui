# V2 Release Status — 2.0.0

- **Status date:** 2026-12-17 (Europe/Istanbul)
- **Application version:** `2.0.0`
- **Branch:** `develop`
- **Released build:** candidate 7, commit `85258a09`, `release.yml` run
  [49994720948](https://github.com/mskomek/hpc-client-gui/actions/runs/49994720948),
  built with `macos_mode=unsigned`
- **Acceptance run:** [50054409718](https://github.com/mskomek/hpc-client-gui/actions/runs/50054409718)
  (manual evidence bundle run 50054083879, evidence merged in PR
  [#87](https://github.com/mskomek/hpc-client-gui/pull/87))
- **Publish run:** [50054605176](https://github.com/mskomek/hpc-client-gui/actions/runs/50054605176)
- **GitHub Release:** [v2.0.0](https://github.com/mskomek/hpc-client-gui/releases/tag/v2.0.0),
  tag `v2.0.0` at `85258a09`

Published package SHA-256 hashes (identical to the accepted candidate 7 files):

- Windows onedir zip: `20767e1a864ac000c0665a61b7fd8dcfc7a641a314f7e65ad3e701d951ca0533`
- Linux AppImage: `7abf93c96acfe392302f1b2790f54e60fbd24ea12dab48b16cb9f4a737969622`
- macOS arm64 DMG: `2cb83f07724f5cd78fc04c9f72a053450a133916c676fdb67f0d412b871914ec`
- macOS x86_64 DMG: `fb781cf90eb817cb5ef18da7a42fccd97ff15a814dd1c2bdb25354a78a0b2c3e`

## Candidate history

Candidate 6 (`release.yml` run
[49917625352](https://github.com/mskomek/hpc-client-gui/actions/runs/49917625352),
commit `422685ce`) passed every build job and M01–M10 on Windows and Linux,
but its acceptance run could not pass because of two release workflow defects:

- The acceptance job downloaded candidate files into the source checkout, so
  the package-input fingerprint check rejected them as uncommitted inputs
  (fixed in `4e353279`).
- A publish run gated and published its own rebuilt packages. Builds are not
  byte-reproducible, so those hashes never match the accepted ones; the gate
  and publish jobs now use the accepted candidate run's files (fixed in
  `29e19701`).

The fixes change the package-input fingerprint, so candidate 7 was built and
accepted again. Candidate 6 package SHA-256 hashes, for reference:

- Windows onedir zip: `9d5cd38578b13de13b1b0671f104fc6e0c8953ea9968142718f623c8b1ef9b16`
- Linux AppImage: `5b34eb06d661dfd5d0ebf76a98abd8cb3eef64397f11d9fcc90897aa3582132e`
- macOS arm64 DMG: `a2374d77428fdb59a6f45dce435ecc1e3aea9da90466d925c52a345efb541359`
- macOS x86_64 DMG: `c56f7bcea7621d967ce19b935349a760d0af49f8cbaba0c0f0b7baa4545c3e38`

## Manual acceptance

M01–M10 scenario definitions are in
[`V2_MANUAL_ACCEPTANCE_M01_M10.md`](V2_MANUAL_ACCEPTANCE_M01_M10.md). The
evidence recorder is [`record_manual_acceptance.py`](../../scripts/record_manual_acceptance.py).
PR [#85](https://github.com/mskomek/hpc-client-gui/pull/85), which adds the
manual-evidence producer, was merged into `main`.

Earlier candidates were superseded by fixes found during acceptance:

- `7352c5ad`: local Back/Forward error in M05 and an empty remote pane after
  reconnect (fixed in `b56adee3`).
- `b56adee3` and later: keyring lookup repeated on every access, splitter
  panes that could collapse, Outputs paths and status for finished jobs,
  finished jobs left RUNNING when Slurm accounting is unavailable, no way to
  close a Script Editor tab, and an error when closing the last editor tab
  (fixed in `3be3f9f7`, `2cd96044`, `8b481cf9`, `0a257e54`, `b5ef4db7`,
  `422685ce`).

Results on candidate 7 (`85258a09`); candidate 6 had passed the same way:

- **Windows:** M01–M10 and all seven checks PASS on the exact Windows package,
  in the Windows11 Hyper-V VM against the owner's local Slurm test VM.
- **Linux:** M01–M10 and all seven checks PASS on the exact AppImage, in the
  Ubuntu-Test VM against the same Slurm test VM.
- **macOS:** unsigned. Both DMGs are covered by
  `release-acceptance/v2.0.0/manual-evidence/MACOS_UNSIGNED_GUI_WAIVERS.json`.

The Windows and Linux steps were executed by an AI agent (Codex) in the lab
VMs under the release owner's explicit authorization. The evidence was
reviewed before recording, and each record's `tester_id` states this.

## Known limitations

The V2 parity inventory (`V2_PARITY_STATUS.md`) lists every feature with a
disposition: 27 COVERED and 9 PARTIAL. The PARTIAL items are documented
limits, not regressions:

- GUI-VISUAL-001: no visual sign-off of the canonical screenshot set.
- GUI-CONN-001/002/003: human prompt capture, live HPC access, and installed
  provider visual capture are not part of automated evidence; M02 covers a
  real SSH connection.
- GUI-CONN-004: LUMI, CINECA, and Pawsey quota adapters are parse-only; no
  TRUBA quota backend; live TRUBA validation is blocked externally.
- GUI-TERM-001: physical-key acceptance is covered only by M03.
- GUI-I18N-001: no human visual language-switch or DPI capture.
- GUI-A11Y-001: no human keyboard or screen-reader audit.
- GUI-JOBS-010: installed provider output streams are unverified.

Updater and settings migration are covered by automated tests only. Rollback
means the previous release, v1.5.8, stays available.

## Known issues

These are minor issues and are not release blockers:

1. The conflict dialog intro sentence still shows the remote folder with
   backslashes; the location row is correct.
2. Dropping files onto a remote folder row uploads into the current folder,
   not into that folder.
3. Closing the app during a transfer gives no confirmation and leaves a
   `.part` file. On Windows, a paramiko prefetch thread error is logged at
   that moment; the transfer is marked Cancelled and the next launch is clean.
4. Job Details shows "Job details could not be parsed" for a job that Slurm
   no longer reports; status and outputs are correct.
5. The trusted executable lint tool `org.hpcclient.ansyslint` is not published
   in the official registry; M07 used ANSYS Fluent Tools 0.3.0 lint.

6. The Script Editor window title keeps the last file name after its last tab
   is closed.

The first publish attempt could not create the `v2.0.0` tag because a
repository rule lets only administrators create `v*` tags. The repository
owner created the tag at `85258a09` and the failed publish job was rerun.

**Current state: RELEASED.** v2.0.0 is published as the latest GitHub Release.
Rollback: v1.5.8 remains available.
