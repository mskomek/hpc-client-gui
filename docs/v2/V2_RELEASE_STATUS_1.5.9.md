# V2 Release Status — 1.5.9

- **Status date:** 2026-12-15 (Europe/Istanbul)
- **Source candidate:** `0f5e0f3de56ec0b679be957d336b8ec6c24ba174`
- **GitHub branch:** `develop`

## User-reported TRUBA result

The user reports manually completing TRUBA verification successfully and has
asked that it be recorded as PASS. This is a user-attested result. The exact
test procedure, execution timestamp, package hash, logs, and screenshots were
not provided, and the assistant did not independently execute a TRUBA test.
The attestation is recorded at
`release-acceptance/v1.5.9/manual-evidence/TRUBA_USER_ATTESTATION.json`.

## Automated validation

- Windows11 architecture regression: 32 passed.
- Focused shell, shortcut, and embedded X server checks: 66 passed.
- Source architecture: 1,307 Python files and 1,336 first-party sources; zero
  files over 500 lines and no dependency cycles.
- `compileall`, Ruff 0.16.8, and i18n drift checks passed.
- GitHub CI run [49399100238](https://github.com/mskomek/hpc-client-gui/actions/runs/49399100238)
  passed for the source candidate.
- GitHub CI run [49489656359](https://github.com/mskomek/hpc-client-gui/actions/runs/49489656359)
  passed for the V2 status and TRUBA attestation update.
- Signed-mode Release Build run
  [49399178800](https://github.com/mskomek/hpc-client-gui/actions/runs/49399178800)
  passed Windows and Linux package builds, packaged GUI smoke, Linux AppImage
  smoke, and the Ubuntu/Fedora/openSUSE compatibility matrix. Its macOS
  candidate builds and runtime smoke passed. Signing failed because the
  protected certificate secret was absent, so that run did not produce the
  unsigned-mode release manifest needed for publication.

## Release status

The user selected unsigned macOS packaging. Unsigned-mode candidate run
[49488998312](https://github.com/mskomek/hpc-client-gui/actions/runs/49488998312)
completed the Windows, Linux, and unsigned macOS package builds, package GUI
smoke checks, unsigned inventory verification, and Ubuntu/Fedora/openSUSE
AppImage compatibility checks. Its final gate failed because the exact
`final-v2-acceptance-1.5.9` artifact has not been submitted; the public release
job was skipped. Candidate artifacts and release metadata remain available in
that Actions run.

The final release workflow requires file-backed manual acceptance records for
Windows and Linux, each covering scenarios M01–M10 and bound to the exact
package hash. At the user's direction, the schema now records explicit
user-authorized waivers for macOS arm64 and x86_64 manual GUI records when the
release uses unsigned macOS packages. This waiver does not skip macOS package
builds, package smoke checks, unsigned inventory verification, or package
hash binding. The reported TRUBA PASS is retained as a separate user
attestation; it does not assert those GUI scenarios.

The dedicated manual-evidence workflow is included in the V2 branch. PR
[#85](https://github.com/mskomek/hpc-client-gui/pull/85) proposes adding the
workflow and its packager to default branch `main`; all CI checks passed, but
GitHub's active branch policy blocked the merge and repository auto-merge is
disabled.

**Current state:** V2 package candidate checks pass in the selected unsigned
mode. The public v1.5.9 release remains unpublished pending Windows and Linux
manual acceptance, the exact acceptance artifact, and availability of its
producer workflow on `main`.

## VM GUI verification update

- **Windows 11 packaged GUI:** clean canonical interactive run 5 tested candidate `0f5e0f3de56ec0b679be957d336b8ec6c24ba174` from release run `49488998312`. The onedir ZIP SHA-256 is `11b54cb2b46e70fea224ceee5a6d46062b6900588798f2dda8cddea4f0509908`. VM `Windows11` was logged in as `test\home` with Explorer session 2. Runner `90bd63d9da0d486b8ef327d9a18df001` exited 0, did not time out, and cleaned staging. The packaged executable and SBOM matched between host and guest. Screenshots and UI Automation snapshots are retained under `manual-evidence/windows/`.
- Windows smoke covered launch/version, navigation, blank connection form cancel, disconnected terminal, empty jobs view, isolated empty files view, harmless editor lint/discard, plugin manager, settings/logs, language switching, and clean close. No endpoint was contacted; no job, transfer, or plugin operation was performed.
- **Ubuntu 24.04.5 packaged GUI:** AppImage SHA-256 `6c5087ce53eec9f5af5b2489e6cd95a1107084aaded81b2f73cadbcf5a60d0ce` matched before launch, and the candidate release manifest's package-input fingerprint matched. The app opened under GNOME/X11; title and logs showed 1.5.9. The harmless `echo ok` lint passed; No was selected at the save prompt and the temporary profile was removed. Screenshots and candidate manifest are retained under `manual-evidence/linux/`. Non-fatal GTK allocation and negative widget-size warnings were recorded.
- Detailed records `WINDOWS_VM_GUI_OBSERVATION.json` and `LINUX_VM_GUI_OBSERVATION.json` are assistant-observed, bounded smoke results. They do not claim human manual acceptance or live-HPC behavior. The earlier Linux SSH blocker is preserved as superseded history in `LINUX_VM_INITIAL_BLOCKED_ENV.json`.
- Repository searches found no formal M01–M10 definitions. The local W01–W10 and L01–L10 labels describe only the observed UI smoke and are not substituted for the required M01–M10 manual plan.
- **TRUBA:** user-reported PASS remains recorded separately in `TRUBA_USER_ATTESTATION.json`; no assistant reproduction is claimed.
- **macOS:** per the user decision, no GUI run or record is included. `MACOS_UNSIGNED_GUI_WAIVERS.json` binds both unsigned DMG waivers to the candidate commit, fingerprint, and package hashes. Automated macOS build, packaged smoke, and unsigned inventory checks remain required and passed in run `49488998312`.

**Current release state: NO-GO / unpublished.** Candidate package builds and automated compatibility jobs passed, and both VM GUI smoke checks are complete. The exact final acceptance artifact is still absent: the release workflow requires Windows/Linux M01–M10 human manual acceptance records bound to these packages. The VM smoke reports cannot replace those records. The unsigned macOS waiver schema and its focused tests are local changes and have not yet passed GitHub CI. PR [#85](https://github.com/mskomek/hpc-client-gui/pull/85) remains open; its evidence-bundle producer must be available on `main` before it can be dispatched. GitHub's review policy currently blocks merging it.
