# Packaged wx manual acceptance scenarios M01–M10

**Drafted for release-owner approval.** These scenarios adapt the existing wx
manual GUI plan, packaged smoke gate, and platform audit checklists into the
ten release-recorded scenarios. Run them against the exact packaged candidate
that will be submitted for acceptance. Use a disposable profile and redact
screenshots and logs. Never capture passwords, MFA responses, private keys,
tokens, or sensitive remote paths.

The connection and transfer scenarios use an SSH host the tester owns or is
authorized to use. Select that host's existing OpenSSH address, account,
authentication method, and host-key policy. The scenarios prescribe no cluster,
queue, partition, username, or authentication settings. For scheduler actions,
use only a scheduler and job command already documented by the host owner.

## Scenarios

### M01 — Launch the packaged application

- **MANUAL_CHECKS:** `launch`
- **Preconditions:** Exact Windows or Linux release package; disposable profile; normal desktop session.
- **Steps:**
  1. Launch the packaged application from its installed or extracted location.
  2. Confirm the main wx window appears without a crash, blank surface, or blocking error.
  3. Resize the window and inspect the main tabs and primary actions.
- **Expected result:** The packaged app starts, its main interface is usable, and resize does not hide primary actions.
- **Evidence:** `M01-launch.png`; `M01-launch.log` if startup reported a warning or error.

### M02 — Connect to an authorized SSH host

- **MANUAL_CHECKS:** `connection`
- **Preconditions:** An SSH host the tester owns or may access; working host details and authentication already provided by that host's owner.
- **Steps:**
  1. Add a connection profile using the host's actual connection details and the app's supported authentication flow.
  2. Review and accept the host key only when its fingerprint is verified through the host owner's trusted process.
  3. Connect and confirm the app reports a live session; disconnect normally.
- **Expected result:** The app connects to the authorized host, shows a live session, and disconnects without losing the profile.
- **Evidence:** `M02-connection.png`; `M02-connection.log` with hostnames, account names, and paths redacted.

### M03 — Use terminal input and keyboard shortcuts

- **MANUAL_CHECKS:** `connection`, `terminal`
- **Preconditions:** Successful M02 connection to the same authorized SSH host.
- **Steps:**
  1. Open the embedded terminal and run a harmless command documented for that host, such as displaying the current directory.
  2. Confirm typed text and returned output are visible.
  3. Test the platform's terminal interrupt shortcut and the app's copy shortcut with selected text; resize the terminal pane.
- **Expected result:** Input and output work, interrupt and copy have distinct expected behavior, and terminal dimensions update without blocking the UI.
- **Evidence:** `M03-terminal.png`; `M03-terminal.log` with command arguments and remote paths removed.

### M04 — Browse files and transfer a harmless file

- **MANUAL_CHECKS:** `files`
- **Preconditions:** M02 connection; one disposable local text file and a writable test directory on the authorized host.
- **Steps:**
  1. Navigate local and remote panes to the prepared test locations.
  2. Upload the text file, wait for completion, then download it under a different local name.
  3. Compare the original and downloaded contents, then remove only the test files you created.
- **Expected result:** Navigation, upload, download, progress, and completion state are correct; file contents match.
- **Evidence:** `M04-files.png`; `M04-transfer.log` with filenames and paths redacted as needed.

### M05 — Exercise directory and transfer safeguards

- **MANUAL_CHECKS:** `files`
- **Preconditions:** M02 connection; at least two disposable files and a test directory on the authorized host.
- **Steps:**
  1. Navigate directories, select multiple entries, and use the context menu on both selected and unselected entries.
  2. If supported by the desktop, drag a local file to the remote test directory and a remote file between panes.
  3. Repeat a transfer to an existing test filename and inspect the conflict prompt; cancel or choose the intended safe action.
- **Expected result:** Selection targets are explicit, drops use the target directory, and overwrite/conflict safeguards remain visible.
- **Evidence:** `M05-files-safeguards.png`; `M05-transfer.log` with paths redacted.

### M06 — Inspect a scheduler job and output

- **MANUAL_CHECKS:** `jobs`
- **Preconditions:** An authorized SSH host with a scheduler the tester is allowed to use, plus a harmless job command and submission instructions supplied by that host's owner. Do not assume a scheduler is installed.
- **Steps:**
  1. Submit the harmless job using the host owner's documented command and settings.
  2. Refresh the Jobs view and locate the submitted job.
  3. Open its details and output; allow output to update, then resize the output view.
- **Expected result:** The job is listed with the host-reported state, details and output are readable, and refresh/resize keep the UI responsive.
- **Evidence:** `M06-jobs.png`; `M06-jobs.log` with job identifiers, commands, and paths redacted.

### M07 — Open an installed allowlisted plugin tool

- **MANUAL_CHECKS:** `plugins`
- **Preconditions:** The packaged app's allowlisted ANSYS Trusted Tool is installed and enabled; a harmless sample input file is available.
- **Steps:**
  1. Open Plugin Manager and confirm the tool is shown as installed/enabled.
  2. Open the tool, review its disclosure, select the sample input, and run lint.
  3. Inspect a result and close the tool normally.
- **Expected result:** Only the allowlisted tool launches; disclosure, result, and any failure state are clear and the app remains responsive.
- **Evidence:** `M07-plugin.png`; `M07-plugin.log` with file paths redacted.

### M08 — Edit and save a file

- **MANUAL_CHECKS:** `files`
- **Preconditions:** M02 connection and a disposable local or remote text file.
- **Steps:**
  1. Open the file in the editor and make a harmless text change.
  2. Save, close, and reopen the file.
  3. Confirm the saved change remains and that a second open of the same file does not create an unintended duplicate.
- **Expected result:** The editor shows the dirty state, saves successfully, clears the dirty marker, and reopens the saved contents.
- **Evidence:** `M08-editor.png`; `M08-editor.log` with file paths and contents redacted.

### M09 — Shut down during background activity

- **MANUAL_CHECKS:** `shutdown`
- **Preconditions:** M02 connection; a disposable transfer or job-output refresh that can safely be cancelled or allowed to finish.
- **Steps:**
  1. Start the selected background activity and confirm its progress is visible.
  2. Close the application using its normal close control.
  3. Relaunch the app and check that no stale window or unresponsive worker remains.
- **Expected result:** Shutdown completes without a crash, frozen window, or late UI callback; relaunch works normally.
- **Evidence:** `M09-shutdown.png`; `M09-shutdown.log`.

### M10 — Verify settings and a short repeat session

- **MANUAL_CHECKS:** `launch`, `connection`, `terminal`, `files`, `shutdown`
- **Preconditions:** Exact release package; disposable profile; same authorized SSH host and disposable test file used above.
- **Steps:**
  1. Change one reversible preference, such as the Jobs refresh interval, and apply it.
  2. Restart the app, reconnect to the authorized host, and open the terminal and test file.
  3. Confirm the preference persists, then disconnect and close the app normally.
- **Expected result:** The preference persists, the packaged app reconnects and opens its work surfaces, and normal shutdown succeeds.
- **Evidence:** `M10-repeat-session.png`; `M10-repeat-session.log` with remote details redacted.

## Recording and file layout

Capture the listed evidence files under a local evidence directory. Run the
interactive recorder once for Windows and once for Linux, using the exact
package, full candidate commit, package-input fingerprint, tester identity,
and evidence directory for that platform:

```text
python scripts/record_manual_acceptance.py --version 2.0.0 --platform windows --package <package-path> --commit <full-commit> --package-input-fingerprint <sha256> --tester-id <tester-id> --evidence-dir <captured-evidence>
python scripts/record_manual_acceptance.py --version 2.0.0 --platform linux --package <package-path> --commit <full-commit> --package-input-fingerprint <sha256> --tester-id <tester-id> --evidence-dir <captured-evidence>
```

The default destination is `release-acceptance/v<version>/manual-evidence/`.
Each run writes `<platform>.json` in that directory and copies referenced
evidence under `<platform>/` using safe relative POSIX paths. The
recorder asks for every M01–M10 result, each of the seven `MANUAL_CHECKS`, and
the exact confirmation phrase `I personally performed these tests` before it
writes anything. Any FAIL produces a FAIL record.

For an unsigned macOS release (`macos_mode=unsigned`), macOS has no GUI
acceptance record. Instead the final acceptance JSON carries
`manual_acceptance_waivers` for `macos_arm64` and `macos_x86_64`, in the
existing `hpc-client-gui.manual-acceptance-waiver/1` format validated by
`scripts/final_acceptance_schema.py`, bound to the candidate commit,
package-input fingerprint, and each macOS package SHA-256 (see
`release-acceptance/v1.5.9/manual-evidence/MACOS_UNSIGNED_GUI_WAIVERS.json` for
the shape). Windows and Linux always require human PASS records.
