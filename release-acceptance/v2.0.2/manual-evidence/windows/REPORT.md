# Windows acceptance report — HPC Client GUI 2.0.2

Agent-executed manual acceptance evidence. Package SHA-256 verified as `985889baddb6da16f1da8c0e2d074163ed0a403db1fde5ed83b827e81a245275`.

| Scenario | Result | Evidence |
|---|---|---|
| M01 | PASS | evidence/M01-main.png |
| M02 | PASS | evidence/M02-connect.png; evidence/M02-reconnect-files.png |
| M03 | PASS | evidence/M03-terminal.png; evidence/M03-size.png; evidence/M03-copy-verify.png |
| M04 | PASS | evidence/M04-uploaded.png; evidence/M04-dl-list.png; evidence/M04-hash-remote.png |
| M05 | PASS | evidence/M05b-drag-plan.png; evidence/M05b-uploaded.png; evidence/M05b-menu-local-selected.png; evidence/M05b-menu-local-unselected.png; evidence/M05b-menu-remote-selected.png; evidence/M05b-menu-remote-unselected.png; evidence/M05b-divider-before.png; evidence/M05b-divider-after.png |
| M06 | PASS | evidence/M06-submit.png; evidence/M06-job27-details.png; evidence/M06-outputs.png |
| M07 | PASS | evidence/M07-disable-result.png; evidence/M07-selected-enabled.png; evidence/M07-lint-result.png |
| M08 | PASS | evidence/M08-saved.png; evidence/M08-reopen.png; evidence/M08-verify.png |
| M09 | PASS | evidence/M09-big-transfer-active.png; evidence/M09-close.png; evidence/M09-relaunch-final.png |
| M10 | PASS | evidence/M10-settings.png; evidence/M10-persisted.png; evidence/M10-reconnected2.png; evidence/M10-editor-reopen.png |
| X11 | PASS | evidence/X11-xclock.png; evidence/X11-after-30.png; evidence/X11-profile-reset.png |

M04 note: original and downloaded local files match at SHA-256 `B49287F4CE25712D676C2E9C666DA3DD17339243511B01A7ED2060AD3C221D82`. Auto text transfer normalized CRLF to LF on Linux: local original 33 B (CRLF), remote 32 B (LF), and remote hash `5ed42b5cefd6b54fe2bc45e6407d538f325ea13a0a6f0e4d95e8fd247eddb3c2` equals the local LF-normalized bytes.

M05b follow-up confirms successful new-file local→remote drag, SSH presence, selected/unselected context menus in both panes, and 90 px sash movement. Full per-scenario observations are in M01.log–M10.log and M05b.log; X11 observations are in X11.log.
