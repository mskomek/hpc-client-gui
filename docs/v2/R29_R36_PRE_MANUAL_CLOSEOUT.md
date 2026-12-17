# R29–R36 pre-manual closeout

> Historical snapshot: the environment limitations below describe the initial pre-manual closeout. Later Windows 11 and Ubuntu 24.04.5 packaged GUI smoke runs completed on candidate 1.5.9; their bounded observations are recorded in [V2_RELEASE_STATUS_1.5.9.md](V2_RELEASE_STATUS_1.5.9.md). Those smoke runs do not provide the required human M01–M10 acceptance or a final release PASS.

## Decision and provenance

- **Pre-manual readiness: NOT READY.** Linux native reload acceptance and Linux packaging are unverified; both macOS packaged input smokes remain unverified; the seven P0 parity rows remain PARTIAL; exact-candidate certification is incomplete.
- **Final release readiness: NO-GO.** No manual acceptance records exist in this task, and release publishing was not run.
- Repository: `mskomek/hpc-client-gui`; PR #84 remains OPEN/DRAFT.
- Verified base: `dd3292f49d836d5a900eabb7eb90b4d6cd69c18a`. The PR remote and local base matched when work began. The active checkout is the PR worktree at `C:\Users\mskomek\.codex\worktrees\r16-pr84-reconciliation\pr-source` (local worktree branch alias `codex/r16-pr84-integrated-20261202`; PR branch `codex/qt-to-wx-cleanup-20261125`).
- R29–R36 edits are **uncommitted**. There is no new candidate commit SHA and no release package fingerprint for these edits. Results below refer only to the modified local worktree, never to a prior commit's Windows suite or packages.
- The pre-existing untracked `docs/v2/V2_PRE_MANUAL_ACCEPTANCE_HANDOFF.md` and `docs/v2/manual-results/` were preserved and not read or changed.
- Local source snapshot SHA-256: `6d2637bd5aad4148ecdb5e9c7a1b4dac189536f51be0664dae3de96cdee38850`. This fingerprint labels the uncommitted source/test/workflow state; it is not a candidate Git commit and excludes this report plus the two pre-existing untracked paths above.

## Work status

| Area | Local work completed | Result / remaining gate |
|---|---|---|
| R29 Linux WebView | Added bounded lifecycle telemetry, navigation-generation tracking, per-document IDs, explicit xterm readiness events, stale/identity-less message rejection, and failure telemetry in the native test. | **Unresolved / BLOCKED_ENV.** The failed CI attempt did not contain the new telemetry. No valid Linux GTK/WebKit2 run was available to distinguish message-handler loss from document/renderer initialization failure. A timeout increase or retry was not used. |
| R30 AppImage | Extended `doctor environment` and the distro smoke to check WebKit backend availability, embedded terminal assets, Qt absence, AppImage extraction, and shared libraries. | **Not run.** No AppImage was built; native preflight is blocked by full Linux test VMs. Ubuntu 24.04, Fedora 43, and openSUSE Leap 16.0 compatibility are not certified. |
| R31 macOS input | Changed focus sequencing to request native WebView focus before JS focus; added explicit Accessibility, post-event, and event-listening capability diagnostics. | **Unresolved / BLOCKED_ENV.** The previous hosted macOS runs had no DOM focus and zero xterm/SSH input counters. No real packaged ARM64 or x86_64 run was available to prove native key delivery. |
| R32 shared terminal | Added document identity, generation-aware readiness, telemetry, stale callback rejection, and correlated snapshot telemetry while retaining the existing session generation and bounded fragment transport. | **Partial.** Focused bridge and regression tests passed, but the Linux reload defect and real cross-platform packaged behavior are not verified. |
| R33 P0 parity | Added both-direction connection language round trips, shell/Jobs TR→EN→TR coverage, native-focus ordering coverage, and expanded structural resize checks. | **Partial.** All seven rows remain PARTIAL in the canonical parity ledger; row-by-row assessment follows. |
| R34 Jobs / TRUBA | Added synthetic provider stream replay for multi-job ordering, partial/malformed files, replacement/truncation, reconnect generations, follow cancellation, and malformed provider declarations. | **Synthetic automation improved; production stream BLOCKED_EXTERNAL.** No TRUBA/Kole job was started, cancelled, or modified. |
| R35 acceptance artifact | Added a read-only manual-evidence bundle workflow and hash manifest producer; acceptance now verifies exact producer run, candidate package bytes, all evidence file hashes, and bundle identity. | **Infrastructure prepared; no acceptance artifact created.** Missing records fail closed. The only valid manual result is still a human-submitted, candidate-bound result. |
| R36 certification | Ran focused suites, Ruff, i18n, architecture checks, and active-suite collection. | **Not certified.** Windows11 was Saved; Linux VMs were full; macOS package runners were unavailable; there is no final candidate SHA. Full exact-source GUI and package matrix were not run. |

## P0 parity assessment

These assessments use the feature contract in `GUI_FEATURE_PARITY_BASELINE.md`, current statuses in `V2_PARITY_STATUS.md`, and current source/tests. The repository retains the old Qt implementation under the separately gated legacy tree; the baseline table is the current V1 behavior contract. None of these rows is promoted to COVERED here.

### GUI-CONN-001 — profiles and session lifecycle — PARTIAL

1. **Current implementation:** `wx_connection.py` and `wx_connection_dialog.py` compose saved profile selection, profile editing, connect/disconnect, and session replacement.
2. **V1 behavior contract:** select a profile; connect/disconnect; create, edit, save, select, and remove saved profiles.
3. **V2 gap:** no remaining deterministic profile-state defect was identified in the exercised tests; desktop prompt/layout capture and current-candidate native acceptance are absent.
4. **Automated coverage:** profile lifecycle, provider storage, session replacement, reconnect generation, and real wx event chains; this task's connection/quota focused batch passed 103 tests plus 9 subtests.
5. **Coding needed:** no further safe code change identified from current local evidence. A missing observed failure must not be guessed at.
6. **Test needed:** rerun the focused profile and session suite on the final candidate SHA; add a regression only if native acceptance exposes a reproducible defect.
7. **Native validation:** Windows11 guest was Saved, so no current-candidate guest validation; loopback SSH tests are synthetic/local and do not prove live HPC behavior.
8. **Human acceptance:** confirm profile selection, save/edit/remove, prompt wording, and visible state in the packaged application.
9. **Closure evidence:** `V2_PARITY_STATUS.md` and its linked execution evidence still say PARTIAL; current focused tests do not include a current-candidate native capture.

### GUI-CONN-002 — SSH authentication, MFA, host keys, and jump hosts — PARTIAL

1. **Current implementation:** wx connection/session adapters use the SSH client for password, key, encrypted-key, MFA, host-key decisions, and jump-host forwarding.
2. **V1 behavior contract:** retain credential modes, optional MFA, host-key decisions, jump host, and advanced connection settings; never expose secrets in logs.
3. **V2 gap:** no live HPC authentication or desktop prompt capture; actual provider authentication remains external to loopback fixtures.
4. **Automated coverage:** optional SSH credentials, negative authentication, disposable real SSH, jump-host loopback, key decryption, cancellation, and persistence; included in the 103-test focused connection/quota run.
5. **Coding needed:** none established by current automated evidence. Do not invent a provider authentication rule.
6. **Test needed:** repeat loopback auth and cancellation tests on the final SHA; preserve the negative-auth and jump-host cases.
7. **Native validation:** no live HPC host was contacted; no current Windows11 guest run.
8. **Human acceptance:** inspect packaged password/key/MFA/host-key prompts and verify expected focus and wording.
9. **Closure evidence:** row remains PARTIAL because live HPC and human prompt evidence are missing, not because loopback behavior was represented as live.

### GUI-CONN-003 — providers, templates, and capability metadata — PARTIAL

1. **Current implementation:** provider/plugin templates and declarative capability metadata feed the connection dialog; generic connection logic is provider-neutral.
2. **V1 behavior contract:** select a provider/template and expose provider capabilities without embedding provider names in generic logic.
3. **V2 gap:** installed-provider visual capture and current packaged discovery are missing; test fixtures do not prove a user's installed provider set.
4. **Automated coverage:** provider capabilities, plugin V2, template provenance/storage, malformed declarations, and shared installer fixtures.
5. **Coding needed:** none established for the declared template contract; do not add provider-specific behavior without a provider contract.
6. **Test needed:** final-SHA template/provider tests and a native discovery test for each supported installation path.
7. **Native validation:** no current packaged provider menu capture or actual installed external provider validation.
8. **Human acceptance:** inspect provider/template selection and metadata in the packaged GUI.
9. **Closure evidence:** `V2_PARITY_STATUS.md` remains PARTIAL; template fixtures are not treated as installed-provider evidence.

### GUI-CONN-004 — quota consent and fail-closed quota gate — PARTIAL

1. **Current implementation:** quota monitor/runtime binds consent, backend, scope/subject, timeout, status, and connection gating; NERSC query behavior has loopback SSH tests.
2. **V1 behavior contract:** show quota consent, backend, scope/subject, status, and block safely when quota state is unavailable or unsafe.
3. **V2 gap:** LUMI, CINECA, and Pawsey remain parse-only pending identity-bound query contracts; TRUBA quota backend is not implemented; no live provider validation exists.
4. **Automated coverage:** quota monitor/runtime, session-scoped quota, bounded wire behavior, consent, stale callback, timeout, and NERSC loopback tests; included in the 103-test focused connection/quota run.
5. **Coding needed:** provider-specific querying requires verified command/API, identity, and scope contracts. TRUBA's current [official FAQ](https://docs.truba.gov.tr/5-sikca_sorulan_sorular/index.html) describes core-hour quota exhaustion and directs users to the portal/support process; it does not document a machine-readable current-usage query. No guessed adapter was added. This is a contract gap, not proof that no private command exists.
6. **Test needed:** provider contract fixtures once authoritative contracts are available; current parser and fail-closed tests remain required.
7. **Native validation:** no provider endpoint or production TRUBA/Kole service was used.
8. **Human acceptance:** confirm consent explanation and displayed quota scope/status in the packaged UI after supported providers are defined.
9. **Closure evidence:** PARTIAL is accurate; provider-contract and live endpoint evidence are BLOCKED_EXTERNAL and not converted to PASS.

### GUI-I18N-001 — runtime Turkish/English switching — PARTIAL

1. **Current implementation:** shared i18n catalog updates the wx shell and subscribed dialogs/views at runtime.
2. **V1 behavior contract:** Turkish/English menu, flags, and live label refresh across the application.
3. **V2 gap:** complete all-window visual switch capture on current packages is absent; strings and layout appearance are not human-reviewed.
4. **Automated coverage:** added shell and Jobs TR→EN→TR coverage; connection quota dialogs test both EN→TR→EN and TR→EN→TR. The added i18n batch passed 10 tests.
5. **Coding needed:** no uncovered translation-key defect was established; keep the catalog checks active.
6. **Test needed:** final-SHA sequence coverage for each remaining stateful window and a complete application screen inventory.
7. **Native validation:** no current Windows11/Linux/macOS packaged language-switch run.
8. **Human acceptance:** visually inspect truncation, flags, translated labels, and retained user-entered form data after both sequences.
9. **Closure evidence:** `check_i18n.py` passed, but the parity row remains PARTIAL pending full-window/current-package evidence.

### GUI-TERM-001 — xterm terminal, bridge, and native input — PARTIAL

1. **Current implementation:** vendored xterm.js in wx WebView; structured bridge, PTY input/resize, local-only assets, generation-aware reconnect, and Linux fragment transport.
2. **V1 behavior contract:** terminal tabs and input, command execution, VT/xterm graphics, Unicode/paste, PTY resize, reconnect, snapshot/readback, and safe teardown. The legacy hidden quick-command row is not a visible behavior requirement.
3. **V2 gap:** Linux WebKit2 reload does not produce the expected ready acknowledgement in the reported failed attempt. macOS packaged native keyboard-to-PTY input is also unproven.
4. **Automated coverage:** telemetry/document-identity and bridge tests; loopback SSH, Unicode, paste, resize, readback, delayed/stale response, reconnect, and teardown focused tests. Prior focused host batches passed; these are not a successful Linux-native reload run.
5. **Coding needed:** lifecycle telemetry and stale-document rejection were added; native root cause remains open until telemetry from a valid Linux run isolates the failed stage.
6. **Test needed:** repeat the native reload case 20 times in isolation and in mixed order, then cover multiple tabs, reconnect, stale responses, paste, resize, snapshot, and shutdown on that same environment.
7. **Native validation:** BLOCKED_ENV: Ubuntu-Test and Kole Ubuntu-Test had full root disks; no Linux GUI test was run. Windows11 was Saved. No actual macOS runner was available.
8. **Human acceptance:** physical keyboard input, visible terminal echo, clipboard integration, and normal close on each supported desktop.
9. **Closure evidence:** `test_terminal_native_wire_r16.py` now includes lifecycle telemetry in failures, but the failed GitHub run predates these changes and no new native result exists. Do not mark covered.

### GUI-VISUAL-001 — cross-framework layout and visual parity — PARTIAL

1. **Current implementation:** wx sizers, minimum-size handling, scrollable content, and detached-window lifecycle; automated structural resize probes remain present.
2. **V1 behavior contract:** compare canonical Qt/wx screenshot pairs and structural layout evidence for the integrated shell and key dialogs.
3. **V2 gap:** `audit/GUI_VISUAL_PARITY_REPORT.json` and `audit/gui-screenshots/wx/HASHES.json` are absent from this worktree; the referenced canonical screenshot set cannot be verified here. No genuine Qt/wx image comparison was produced.
4. **Automated coverage:** `test_wx_layout_resize.py` passed 2 tests on the Windows host, including repeated bilingual resizing, tab selection, minimum size, clipping/overflow, and detached-window checks. Host structural checks are not a DPI or monitor certification.
5. **Coding needed:** none can be justified without the authoritative comparison images and a measured visual defect.
6. **Test needed:** restore/identify the canonical inputs through the approved evidence path, then run image/geometry comparisons on the candidate.
7. **Native validation:** no physical DPI matrix, multi-monitor move/resize, or final packaged screenshot run.
8. **Human acceptance:** inspect real display scaling, monitor transitions, visual spacing, clipping, and detached window placement.
9. **Closure evidence:** the structural sweep is useful partial evidence; missing baselines, physical DPI, and human review keep this row PARTIAL.

## GUI-JOBS-010 — TRUBA stdout/stderr definitions — PARTIAL / BLOCKED_EXTERNAL

- **Contract and implementation:** the current row requires the active provider to declare stdout/stderr channels, refreshed for the active profile/session. The resolver uses provider definitions; the TRUBA-named plugin helper in tests is only a synthetic fixture.
- **Automated additions:** `test_gui_jobs_010_synthetic_stream_replay.py` covers running/completed jobs, multiple jobs, out-of-order events, partial/malformed output, reconnect generation, truncation/replacement, follow cancellation, and malformed provider declarations. Focused Jobs/output tests passed 38 tests; `test_wx_jobs_files_outputs.py` passed 7 tests including active-session provider refresh.
- **Remaining external evidence:** no production TRUBA stream recording or installed production provider payload is in the repository. No production TRUBA/Kole operations were performed. Sanitized recorded-stream replay remains BLOCKED_EXTERNAL until a real recording is supplied.
- **Closure rule:** do not mark COVERED based only on synthetic data.

## R35 acceptance artifact path

The prior release flow consumed `final-v2-manual-evidence-<version>` but had no repository workflow to produce that artifact. This work adds `.github/workflows/manual-v2-evidence.yml` and `scripts/package_manual_evidence_bundle.py`:

1. Dispatch the producer from the repository default branch with `version` and a full `source_commit`.
2. That commit must contain the human evidence bytes under `release-acceptance/v<version>/manual-evidence/`. The producer treats those files as inert data, rejects empty/unsafe input and symlink/path escapes, creates `BUNDLE_MANIFEST.json` with source/producer commits and per-file SHA-256/size, and uploads `final-v2-manual-evidence-<version>`.
3. Acceptance mode selects that exact producer run ID. It verifies the run came from the dedicated successful default-branch workflow, downloads the artifact from that run, and checks the bundle manifest, file inventory, candidate release run/jobs, candidate package bytes, current package-input fingerprint, Windows/Linux M01–M10 records, explicit unsigned macOS manual-record waivers, and evidence hashes.
4. Missing Windows/Linux manual records, missing or tampered evidence bytes, or missing/misbound unsigned-mode macOS waivers fail closed. The workflow cannot manufacture a human PASS. No final acceptance artifact was generated in this task.

The input source commit path is separate from the protected `docs/v2/manual-results/` tree. No files were added to that protected tree.

## R36 verification and environment inventory

**Passed on the modified Windows host worktree:**

- Acceptance producer/schema/workflow tests: 35 passed; manual evidence boundary and legacy-suite boundary checks: 10 passed.
- Final acceptance, release gate, release manifest, provenance, and bundle producer group: 82 passed, 2 subtests passed.
- Connection/quota focused integration: 103 passed, 9 subtests.
- Synthetic Jobs/output/follower batch: 38 passed; wx Jobs output/session refresh: 7 passed.
- Language sequence batch: 10 passed.
- wx layout resize sweep: 2 passed (379.58 seconds).
- macOS smoke diagnostic/focus-order unit batch: 15 passed.
- Final combined R29/R30/R31/R34/i18n focused batch on the modified worktree: 73 passed in 32.38 seconds.
- `python scripts/check_i18n.py`: key, reference, and hardcoded UI text checks passed.
- `python scripts/check_source_architecture.py --mode full`: 1,208 Python files and 1,236 first-party sources checked; zero over 500 lines.
- `python scripts/source_architecture_loc.py`: passed.
- Ruff across `src`, `scripts`, and `tests`: passed. `git diff --check`: passed after the final code and documentation edits.
- Active V2 test collection: 4,129 tests collected. On this Windows host, an installed third-party `tests` package shadows the repository's namespace package; collection used an in-memory package-path shim and made no repository change for that host collision.

**Not run / blocked:**

- Windows11 exact-source full suite: VM state was Saved. The previous 4,017 PASS result belongs to an earlier SHA and is not reused.
- Full test execution and full exact-source CI: not run on this uncommitted candidate.
- R29 Linux native 20-run/reload matrix, Linux full suite, AppImage build, and Ubuntu/Fedora/openSUSE package matrix: BLOCKED_ENV by VM storage.
- macOS ARM64 and x86_64 packaged native-input smoke: BLOCKED_ENV; no real Mac desktop evidence.
- Windows packaged smoke for this modified worktree: not built. No three-platform packages or SHA-256 set exists for a final candidate.
- Release gate: expected NO-GO; no publish, merge, or release action was performed.
- `qt_removal_gate.py`: NO-GO with 7 open P0 rows, absent current packaged/manual evidence, and zero Qt imports, production files, dependency records, or packaging blockers.

**Read-only storage inventory; no cleanup performed:**

- Ubuntu-Test: `/` 97 GiB total, 92 GiB used, about 193 MiB available (100%); `/dev/shm` 100% used. Root inodes about 18% used.
- Kole Ubuntu-Test: `/` 100% used, about 219 MiB available. Earlier inventory found large task-scoped temporary/cache trees. No user files, caches, VM disks, or other project data were deleted.
- These conditions block native Linux work until storage is safely recovered by the owner. No destructive cleanup was attempted.

## Remaining gates

1. Free Linux VM storage through an authorized cleanup decision and rerun R29 telemetry on the exact modified candidate; isolate and prove the GTK/WebKit2 reload failure before calling it fixed.
2. Build and exercise the real AppImage in Ubuntu 24.04, Fedora 43, and openSUSE Leap 16.0, including Ubuntu native SSH/SFTP/terminal GUI paths.
3. Run packaged ARM64 and x86_64 macOS smoke on real desktop-capable runners and prove native keyboard delivery through the complete input chain.
4. Obtain authoritative quota-provider contracts and a sanitized production TRUBA stream, then add only verified provider behavior and replay evidence.
5. Restore approved Qt/wx visual comparison inputs and complete real DPI/multi-monitor/human review.
6. Select a final commit SHA, run exact-source Windows/Linux/macOS certification and package hashes, then perform the human manual plan against those exact packages. Keep final release NO-GO until that evidence exists.
