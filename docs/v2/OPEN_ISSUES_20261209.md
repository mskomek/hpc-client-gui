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
| GUI-NO-FTP | The desktop GUI has no FTP connection mode; FTP exists only as `--transport ftp` for CLI file commands. | The FTP backend and the GUI transfer queue work together (Kole run below), but a user cannot pick FTP in the login window. Product decision needed. |
| JOB-STATE-SACCT | `job_state_command` uses `sacct`; on clusters with accounting disabled it returns the error text ("Slurm accounting storage is disabled") instead of a state. | Seen on the Kole lab. `squeue`/`scontrol` paths are unaffected. |
| OLE-DRAG-REAL | The remote-to-local drag crash (`combase.dll` 0xC0000005) is fixed by deferring the drop transfer, but a real mouse OLE drag has not been replayed. | Needs a hands-on drag in the packaged app. |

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

## Kole lab acceptance (2026-12-09)

Real FTP (vsftpd) and SFTP on the Kole `login-control01` VM, driven from the
Windows11 test VM through the application's own transfer queue
(`_start_file_transfers`) and the real conflict dialog. All 39 distinct
checks passed (run 3: 35 transfer checks; run 4: 4 job checks through the
app Slurm backend after the CLI path was refused by its access gate):

| Area | Result |
| --- | --- |
| FTP 12 x 4 MB upload / download (sha256) | 1.76 / 3.72 MB/s (serial by design) |
| SFTP parallel 1 upload / download | 2.97 / 5.41 MB/s |
| SFTP parallel 4 upload / download | 4.31 / 6.32 MB/s |
| Pause (stop after current) then resume, FTP and SFTP p4 | PASS, all files verified |
| Interrupt at 20 MB of 64 MB, then Resume button: FTP up, FTP down, SFTP up | PASS, sha256 equal |
| Conflict dialog, every option, FTP and SFTP: overwrite, overwrite if newer, if size differs, if size differs or newer, skip, rename, cancel (resume above) | PASS |
| Job script uploaded over FTP, `sbatch`, `squeue` parse, `scontrol` details parse, `scancel` | PASS (job stays PENDING: compute nodes could not be resumed on Kole) |

Not covered: jobs reaching RUNNING/COMPLETED (compute VMs down), the GUI
CLI-gated commands (remote CLI access is off by default), and real-mouse
drag-and-drop.
