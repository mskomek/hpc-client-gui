# V2 Release Status — 1.5.9

> Historical candidate record: application metadata was advanced to 2.0.0 after
> this report. The evidence below remains bound to the 1.5.9 packages and does
> not transfer to 2.0.0. See [the 2.0.0 status](V2_RELEASE_STATUS_2.0.0.md).

- **Status date:** 2026-12-15 (Europe/Istanbul)
- **Exact package candidate:** commit `c0d84db4284ec3fcb97ee618fd21eb5d7d4f3482`, branch `develop`
- **Candidate release build:** [run 49544682281](https://github.com/mskomek/hpc-client-gui/actions/runs/49544682281)
- **Package-input fingerprint:** `d818488880929c654269941484ed6124f3b1d6b943efcbdc79ecf4c5e2f23591`
- **Release manifest SHA-256:** `ceb48bbaf03d14212a11b91e1666082eca5cc34b7f99b99bec0b47d49a30d1b6`

## Automated candidate checks

Source CI [run 49544307049](https://github.com/mskomek/hpc-client-gui/actions/runs/49544307049) passed on the candidate commit. Release Build run 49544682281 passed the Windows, Linux, unsigned macOS arm64/x86_64, packaged GUI smoke, unsigned inventory, and Ubuntu/Fedora/openSUSE AppImage compatibility jobs. The candidate was built with unsigned macOS mode and `publish=false`.

The status/evidence update CI [run 49559156304](https://github.com/mskomek/hpc-client-gui/actions/runs/49559156304) passed on commit `b803ea2acb920a727ae5ae0c4371f8de576620ce`. Source quality, architecture, and portable wx contract jobs passed on Ubuntu and Windows; the separate strict Qt migration readiness job was skipped by workflow configuration.

| Platform | Candidate artifact | SHA-256 |
| --- | --- | --- |
| Windows | `hpc-client-gui_windows_onedir.zip` | `4b41b3a81a000ff28b91e04355225be3a3a1571788adb0625ce0be9bbc5946ce` |
| Windows GUI executable inside package | `hpc-client-gui.exe` | `650855bef40d439df057d4dcbd636b30f4abc5248dc004323600fb20d417ad1e` |
| Linux | `hpc-client-gui-1.5.9-x86_64.AppImage` | `6ff522d6547e775bcfdc6e101fd8e937c8cc57a5cb1e9140955966c98b0c011e` |
| macOS arm64 unsigned | `hpc-client-gui_macos_arm64.dmg` | `29f5c4d5e5b7fa79fd717673422a17ad420a6f9175848ad4179360045dd347a7` |
| macOS x86_64 unsigned | `hpc-client-gui_macos_x86_64.dmg` | `007fafcbdd70c6e8fc0520d156d7cf477fcf5b733e24b0671c53a749e30f7f39` |

The Windows package SBOM SHA-256 is `908e2f85911ff018c623dbd22853b24e8a815717a09130c7d9275ae5eec1a607`. Candidate manifest and package hashes are retained with the exact-run observations under [`assistant-observed-candidate-49544682281`](../../release-acceptance/v1.5.9/assistant-observed-candidate-49544682281/README.md).

## VM GUI observations

Both VM checks below are assistant-observed bounded smoke runs. They are not human manual acceptance and do not claim live HPC behavior or satisfy M01–M10.

- **Windows 11:** the canonical `Invoke-Windows11Interactive.ps1` runner completed as `test\home` in Explorer session 2. Run `8921adeb9e5e4a7fa69f4d1a9daa991d` exited 0, did not time out, and cleaned staging. The candidate ZIP hash was checked against the release manifest; the packaged GUI executable and SBOM hashes matched between host and guest. The fresh isolated profile was removed after evidence export. The app showed version 1.5.9; the blank connection form was cancelled; disconnected Terminal, Jobs, Directories, and Files views were opened; harmless `echo ok` lint passed without save or send; Plugin Manager, Settings, and Logs were reviewed read-only; language switching and the No close-prompt path completed. No remote connection, transfer, job, or plugin action was performed.
- **Ubuntu 24.04.5 GNOME/X11:** Codex reported `PASS_WITH_LIMITATIONS` for the exact candidate AppImage. Its SHA-256 matched the release manifest before and after the bounded GUI smoke. Version 1.5.9 opened; harmless `echo ok` lint passed; No was selected at the save prompt and the isolated profile was removed. Non-fatal GTK allocation and libEGL DRI3 warnings were recorded; the UI remained interactive. No TRUBA connection or remote operation was attempted.
- The full Windows and Linux observations, reports, screenshots, UI Automation snapshots, logs, manifest, and file hashes are in [`assistant-observed-candidate-49544682281`](../../release-acceptance/v1.5.9/assistant-observed-candidate-49544682281/README.md). Local W/L identifiers describe these bounded checks only.

## User-reported TRUBA result

The user reports manually completing TRUBA verification successfully and has asked that it be recorded as PASS. This remains a separate user attestation in `release-acceptance/v1.5.9/manual-evidence/TRUBA_USER_ATTESTATION.json`. The assistant did not independently execute a TRUBA test, and the attestation does not claim the Windows/Linux GUI scenarios.

## macOS unsigned decision

Per the user's explicit instruction, there is no macOS GUI run or GUI record. The user-authorized waiver file `release-acceptance/v1.5.9/manual-evidence/MACOS_UNSIGNED_GUI_WAIVERS.json` is sealed against this candidate commit, package-input fingerprint, and both unsigned DMG hashes above. Automated macOS builds, packaged smoke checks, and unsigned inventory verification passed in run 49544682281.

## Release gate and remaining work

The final release gate in run 49544682281 failed at **Fetch final V2 acceptance result** because the exact `final-v2-acceptance-1.5.9` artifact was not submitted. **Publish GitHub Release was skipped. The public 1.5.9 release has not been published.** The package and VM smoke results do not replace the required file-backed human Windows and Linux acceptance records, each covering M01–M10 and bound to the exact candidate package hashes.

Repository searches found no formal definitions for the M01–M10 manual scenarios. The Windows W01–W07 and Linux L01–L10 observations are explicitly not mapped to them. PR [#85](https://github.com/mskomek/hpc-client-gui/pull/85), which adds the evidence-bundle producer workflow, remains open and `BLOCKED` by GitHub review/branch policy. No policy bypass was attempted.

**Current release state: NO-GO / unpublished.** To publish, the project still needs the official M01–M10 manual plan and human Windows/Linux records for this exact candidate, then a successful exact-candidate acceptance run. PR #85 also needs its required review/policy block resolved so its producer workflow is available on `main`; the release workflow must then pass its final gate.
