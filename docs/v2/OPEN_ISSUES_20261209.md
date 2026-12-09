# Open issues and simulated acceptance (2026-12-09)

Items below were investigated and could not be closed with the tools
available. They are recorded so they can be revisited; none is hidden by a
skipped or loosened gate.

## Known unresolved

| ID | Summary | What is known |
| --- | --- | --- |
| W21-CRASH | Rare `0xC000041D` (STATUS_FATAL_USER_CALLBACK_EXCEPTION) in `test_w21_double_close_and_destroy_is_idempotent` on Windows. | Seen once, after a WebView2 `E_ABORT`. 78 targeted attempts (locked profile, destroy at 0/50/150 ms, the exact double-close body) produced no crash. The panel does not retry WebView creation on this path, so "destroy during retry" is ruled out. User-facing risk: closing a terminal tab immediately after opening it. |
| R19-FOCUS | `test_terminal_native_keyboard_acceptance_r19` occasionally misses the 1 s DOM-focus budget. | Seen once without load. Kept on the shared WebView2 profile because a cold profile makes it miss the budget every time. |
| WV2-LOAD-ABORT | WebView2 creation returns `E_ABORT` under heavy CPU load. | Per-test WebView2 profiles remove the shared-profile cause (2 → 0 aborts without load) but not load-induced aborts. |
| TRUBA-QUOTA | No TRUBA quota backend. | docs.truba.gov.tr documents no quota command or output format (quota is shown at arf-ui1 login; 2 TB / 500K inodes for `/arf/home` and `/arf/scratch`). Not implemented without a real sample. |

## macOS

No signing certificate or notarization credentials exist, so macOS builds
are produced in `macos_mode=unsigned` and released as **unsigned with this
documented policy**: users must allow the app in System Settings → Privacy &
Security on first launch. Real-Mac desktop acceptance has no environment
here and is not claimed.

## Simulated HPC acceptance (instead of live clusters)

Live-cluster checks (GUI-CONN-002 MFA/host-key, quota) are covered by a
local fake HPC login node, not a real cluster:

- `tests/test_fake_hpc_lab_shell_end_to_end.py`: the real shell window
  connects to the loopback server with password + MFA + host-key decision,
  runs the reviewed `showquota --json` quota backend, and shows the quota in
  the status bar; disconnect clears it.
- Existing real-wire tests cover password, public key, encrypted key, MFA,
  jump host, host-key policy, Slurm, and quota error paths.
- `python tests/support/fake_hpc_lab.py --mfa 123456 --write-profile` runs
  the same server for hands-on testing (127.0.0.1 only; test credentials are
  printed on start).

This proves the client paths against a simulator; it does not prove
behaviour on TRUBA or any other real cluster.
