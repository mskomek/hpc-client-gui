# File Transfers

> Türkçe: [[File-Transfers-TR]]

Uploads and downloads run through a queue with its own view, so a long transfer
never blocks the rest of the interface.

## Starting a transfer

**Upload selected** and **Download selected** act on the current selection;
drag and drop and the clipboard's paste actions do the same thing. If nothing
is selected, the application says so instead of doing nothing silently.

## Transfer type

**Transfer type** is **Auto**, **Binary**, or **ASCII**, and the panel shows
the effective mode in use. The default is set in Settings — see
[[Settings Reference|Settings-Reference]].

**Auto is the default.** Files with recognized text extensions (including
`.txt`, `.csv`, `.json`, `.py`, `.sh`, `.sbatch`, `.md`, `.xml`, `.yaml`, and
`.toml`) are treated as UTF-8 text: upload converts line endings to LF on the
remote side, and download converts them to the local operating system's line
ending. Other files use Binary mode. ASCII explicitly requests this text
conversion and rejects content detected as binary. Binary transfers preserve
the file bytes. Use Binary whenever byte-for-byte identity or hash comparison
matters; Auto/ASCII line-ending conversion can make local and remote SHA-256
values differ.

## The transfer view

Four tabs: **Queue**, **Transfers** (active), **Failed**, and **Completed**.

Controls:

| Control | Effect |
|---|---|
| **Process Queue** | Start working through the queue |
| **Stop** | Stop after the current transfer finishes |
| **Cancel** / **Cancel all** | Cancel the current transfer or everything |
| **Stop and remove all** | Stop and clear the queue |
| **Retry failed** / **Retry selected** | Requeue failures |
| **Remove selected** | Drop entries from the queue |
| **Clear queued** / **Clear failed** / **Clear completed** | Tidy each list |
| **Set Priority** | Highest, High, Normal, Low, or Lowest |

Progress shows the running item with transferred and total bytes, current
speed, and estimated remaining time. Stopping after the current transfer and
cancelling are both reported explicitly, so you know which one happened.

## Parallelism

The configured parallel transfer limit is shown in the view. Parallel uploads
and downloads use isolated channels; other file operations remain sequential. A
profile can override the global limit — see
[[Connecting and Profiles|Connecting-and-Profiles]].

## Upload plan confirmation

When enabled, an upload shows its plan first: the **Operation** for each entry
(**Upload**, **Create folder**, **Delete existing**), the **Source**, and the
**Destination**. **Start transfer** proceeds; **Don't ask again** turns the
confirmation off.

This is the last point at which you can see that a transfer would delete
something before it does.

## Conflicts

When the destination file already exists, the conflict dialog shows both files
with their size and modification time, and offers:

| Action | Effect |
|---|---|
| **Overwrite** | Replace unconditionally |
| **Overwrite if source newer** | Replace only when the source is newer |
| **Overwrite if different size** | Replace only when sizes differ |
| **Overwrite if different size or source newer** | Either of the above |
| **Resume** | Continue an interrupted transfer |
| **Rename** | Keep both |
| **Skip** | Leave the destination alone |

The choice can be remembered with **Always use this action**, scoped with
**Apply to current queue only** or **Apply only to downloads**.

## Resuming

**Resume** continues an interrupted transfer instead of starting over, which
matters for large files on unreliable links. Transfer state is journaled
locally, so a resume survives restarting the application.

## Verifying integrity

With **Verify transfers with SHA-256 after completion** enabled, source and
destination checksums are compared before a transfer is marked successful. On
the command line the equivalent is `--verify`:

```bash
hpc-client-gui --profile mycluster files download /scratch/$USER/out.csv ./out.csv --verify
hpc-client-gui --profile mycluster files upload ./inputs /scratch/$USER/inputs --recursive --if-exists resume
```

`--if-exists` takes `overwrite`, `skip`, `rename`, or `resume`. See
[[CLI Guide|CLI-Guide]].

## Measuring throughput

**Run remote transfer speed test** uploads and downloads a temporary file of
the configured size on the remote backend, verifies it, removes it, and reports
upload and download rates. It is a genuine round-trip against your cluster, not
an estimate.

## After the queue finishes

An action can run when the queue empties: none, a notification bubble, a
request for attention, a sound, a command, closing the application (once or
always), or a one-time system reboot, shutdown, or suspend.

The one-time variants apply to the next completion only — useful for an
overnight transfer without permanently changing what happens afterwards.

## Walkthrough screenshots

### Windows

1. Local Documents contains upload sample folder
   ![Local Documents contains upload sample folder](assets/windows/26-local-upload-source.png)

2. Local sample text file selected for upload
   ![Local sample text file selected for upload](assets/windows/27-local-upload-file.png)

3. Upload plan targets the project directory
   ![Upload plan targets the project directory](assets/windows/28-upload-file-completed.png)

4. Transfer list shows upload completed
   ![Transfer list shows upload completed](assets/windows/29-upload-file-completed.png)

5. Local upload folder selected
   ![Local upload folder selected](assets/windows/30-upload-folder-source.png)

6. Folder upload plans directory creation and file upload
   ![Folder upload plans directory creation and file upload](assets/windows/31-upload-folder-plan.png)

7. Folder upload completed
   ![Folder upload completed](assets/windows/32-upload-folder-completed.png)

8. Auto, Binary and ASCII transfer types
   ![Auto, Binary and ASCII transfer types](assets/windows/33-transfer-type-menu.png)

9. Downloaded file appears in local Documents
   ![Downloaded file appears in local Documents](assets/windows/34-download-plan.png)

### Ubuntu (Linux)

1. Local upload file and folder ready
   ![Local upload file and folder ready](assets/linux/47-transfer-local-files.png)

2. Confirm upload plan
   ![Confirm upload plan](assets/linux/48-upload-plan.png)

3. File upload completed
   ![File upload completed](assets/linux/49-transfer-completed.png)

4. Folder upload plan includes create-folder step
   ![Folder upload plan includes create-folder step](assets/linux/50-upload-folder-plan.png)

5. Auto, Binary and ASCII transfer types
   ![Auto, Binary and ASCII transfer types](assets/linux/51-transfer-type-menu.png)

6. Remote file downloaded with Completed status
   ![Remote file downloaded with Completed status](assets/linux/118-download-completed-tranfer.png)

## See also

[[Remote File Manager|Remote-File-Manager]] · [[Settings Reference|Settings-Reference]] · [[Troubleshooting|Troubleshooting]]
