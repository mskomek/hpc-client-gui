# V2 Release Status — 2.0.0

- **Status date:** 2026-12-15 (Europe/Istanbul)
- **Application version:** `2.0.0`
- **Branch:** `develop`
- **Candidate build:** not started
- **GitHub Release:** not created

## Version update

The application and CLI version declarations, Windows executable resource
version, macOS bundle defaults, changelog, and current installation and support
pages now use 2.0.0. The release sync script was corrected to update the CLI's
canonical contract module and keep the public version pages in sync. This is a
version and release-note update; it does not claim new runtime behavior.

The previous 1.5.9 candidate was not published. Its package files and evidence
remain historical and cannot be relabeled as 2.0.0: the 2.0.0 artifacts must be
built again and accepted against their own manifest and package hashes.

## Release configuration

- Linux package format: x86_64 AppImage only.
- macOS: unsigned arm64 and x86_64 DMGs, per the user's instruction. No macOS
  GUI acceptance record will be created.
- The user's TRUBA PASS remains attested in the 1.5.9 records. It is not an
  exact-package 2.0.0 result because no 2.0.0 package has been built.

## Remaining before publication

No 2.0.0 candidate artifacts or package hashes exist yet. The 1.5.9 Windows
and Ubuntu GUI smoke records, package manifest, and unsigned macOS waivers are
bound to their earlier candidate and must not be reused. A fresh 2.0.0
candidate build must precede the Windows/Linux manual acceptance and new
unsigned macOS waiver records.

The final gate still requires human Windows and Linux records for M01–M10,
bound to the exact 2.0.0 package hashes. Repository searches have not found
the official M01–M10 scenario definitions. PR
[#85](https://github.com/mskomek/hpc-client-gui/pull/85), which supplies the
manual-evidence producer workflow, remains open and blocked by GitHub review
policy.

**Current state: VERSION METADATA READY / RELEASE NOT READY.** No 2.0.0 tag or
GitHub Release was created. After the candidate build and required acceptance
evidence are available, the final release workflow can publish it.
