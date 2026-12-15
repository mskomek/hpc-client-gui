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
Windows, Linux, macOS arm64, and macOS x86_64, each covering scenarios M01–M10
and bound to exact package hashes. The reported TRUBA PASS is retained as a
user attestation; it does not assert those GUI scenarios.

The dedicated manual-evidence workflow is included in the V2 branch. PR
[#85](https://github.com/mskomek/hpc-client-gui/pull/85) proposes adding the
workflow and its packager to default branch `main`; all CI checks passed, but
GitHub's active branch policy blocked the merge and repository auto-merge is
disabled.

**Current state:** V2 package candidate checks pass in the selected unsigned
mode. The public v1.5.9 release remains unpublished pending the exact manual
acceptance artifact and availability of its producer workflow on `main`.
