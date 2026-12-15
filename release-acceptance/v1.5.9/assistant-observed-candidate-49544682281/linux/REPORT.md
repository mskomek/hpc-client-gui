# Ubuntu-Test: exact 1.5.9 unsigned candidate GUI smoke

**Result: PASS_WITH_LIMITATIONS**

**Record type:** assistant-observed bounded smoke. This is not human manual acceptance. No M01–M10 test mapping was used.

## Candidate identity and artifact verification

| Field | Value |
|---|---|
| Version | 1.5.9 |
| Candidate commit | c0d84db4284ec3fcb97ee618fd21eb5d7d4f3482 |
| Release Build run | 49544682281 |
| Package input fingerprint | d818488880929c654269941484ed6124f3b1d6b943efcbdc79ecf4c5e2f23591 |
| AppImage | /home/test/v2-linux-validation-1.5.9-20261215-candidate-49544682281/hpc-client-gui-1.5.9-x86_64.AppImage |
| Expected SHA-256 | 6ff522d6547e775bcfdc6e101fd8e937c8cc57a5cb1e9140955966c98b0c011e |
| Observed SHA-256 | 6ff522d6547e775bcfdc6e101fd8e937c8cc57a5cb1e9140955966c98b0c011e |
| Adjacent checksum | hpc-client-gui-1.5.9-x86_64.AppImage.sha256 contains the same digest and filename |
| Adjacent checksum file SHA-256 | c3e3f07aeb30d4445445bac1be573460e4c072a9c85e8531fa238a22f5d550c8 |

The AppImage digest matched both the expected digest and the adjacent checksum before launch; it was rechecked after the smoke. The package manifest was not available in this task folder and was not independently inspected. The host agent separately binds the workflow run and source fingerprint.

## Ubuntu session and isolation

- Ran as the existing user test on Ubuntu 24.04.5 LTS (Noble Numbat).
- Active desktop: ubuntu:GNOME on X11, display :10.0, 1364×768.
- HOME and XDG config, data, cache, and state directories were set inside the task-local isolated profile at .smoke-profile.
- Screenshots and retained logs are under evidence/. The isolated profile was removed after copying the relevant app log and retaining the screenshots.
- The test app was closed after answering No to the unsaved-editor prompt. No test app process remained.

## Steps observed

| Capture | Observation |
|---|---|
| L01 | App title showed HPC Client GUI 1.5.9. Connection view showed Disconnected, no saved profiles, and no connection attempt. |
| L02 | Terminal view opened while disconnected; terminal remained blank. |
| L03 | Jobs/Outputs view showed no active jobs. Auto refresh was turned off for the disconnected view. No job controls were used. |
| L04 | Directories view showed empty Scratch and Home panes. No create, delete, upload, or download action was used. |
| L05 | Files view showed the task-local local pane, an empty remote pane, and a transfer queue of 0. No transfer action was used. |
| L06 | Entered only echo ok in the editor and ran Lint. The app reported “Lint passed. No obvious issues found.” The text was not saved or submitted. The UI displayed a default Remote path of ~/jobs/test.slurm after lint; it was not used. |
| L07 | Opened Plugin Manager on the Installed view. It showed no plugins installed. No install, update, or request action was used. |
| L08 | Reviewed Settings without changing its controls. |
| L09 | Reviewed the app Logs view. It contained startup metadata only. |
| L10 | Switched English to Türkçe, back to English, and to Türkçe again. The unsaved-editor close prompt appeared in Turkish; selected No. The app then exited. |

No TRUBA/HPC connection was attempted. No credentials were entered, no remote command or transfer was run, no job was submitted or cancelled, and no plugin was installed or updated.

## Limitations

- Startup emitted non-fatal GTK warnings and criticals: GtkNotebook and GtkCheckButton size assertions, plus negative GTK content allocation warnings. The runtime log also records a libEGL DRI3 warning. The UI remained interactive and the listed checks completed.
- The command shell initially reported a TTY context and that launch produced no visible main window. Starting the app with the active GNOME display and D-Bus context opened it successfully; the bounded checks were completed in that session.
- Plugin Manager displayed an Online status while its installed list was open; no plugin operation was performed.

The screenshots and retained logs were reviewed for credentials and private user content. None was present.

## Evidence and SHA-256

| ID | Evidence path | SHA-256 |
|---|---|---|
| L01 | evidence/L01-connection-version.png | f291d76baa476c031eb4d72b5da45076974ca24a64d006fb155cb17e4a83dcc6 |
| L02 | evidence/L02-terminal.png | 2d9dd0727d3634f0e3a25ee7dd24939e2a96de6cc8cc1a4d98fbd9a180e01c28 |
| L03 | evidence/L03-jobs.png | 551accb4d234bd78b627488806c5b5fe9bb698a58c2ea265e6cec3b074322d86 |
| L04 | evidence/L04-directories.png | f121cf6bb6348a7b24ed360c8345e0fe2a101a29c936de24460ae8d8b6b22c6b |
| L05 | evidence/L05-files.png | 54070e3d55ae0ab7791356ca548a71a0ca928d5fd8229cd178748e903e7b561c |
| L06 | evidence/L06-script-lint.png | 28f304625e53f3d61ae5d98bbfe1aa34a6739ff45859262877cf748875497fde |
| L07 | evidence/L07-plugin-manager.png | 70e70157726183e9c25233914a4474b53c3997deb0fb4b80dbb48a39cf93ba50 |
| L08 | evidence/L08-settings.png | ca1f8988e78e1f4e53637351c17c8c73d73f36ab3ef5127ad4e723f3a77c7034 |
| L09 | evidence/L09-logs.png | 27eeb52088175fcc50e9f30095d8bd941d96c82c99bd00b03369a4c6728b1a88 |
| L10 | evidence/L10-close-prompt-turkish.png | 80a1d7878ad10a0df9192fd0c10ec7669a090a21bd790569c9ab36bed43b3f21 |
| Log | evidence/app-runtime.log | ef3165dc15804d878e75b42c1cc5013b7fb480a9ddce99cf9a013d853cbdb432 |
| Log | evidence/app.log | a032745ca6d42d72a9a394821b3d9261557e4f754ec07de2ab996d82bec6c814 |
