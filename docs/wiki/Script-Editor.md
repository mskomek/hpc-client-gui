# Script Editor

> Türkçe: [[Script-Editor-TR]]

Edit remote scripts in place: open, edit, save back, and submit — without a
manual download and upload cycle.

## Opening and saving

**Open** loads the file at the **Remote:** path; the file manager's **Edit**
and **Edit in new window** actions do the same. Several documents can be open
at once in tabs. **Save** writes the file back, and reports the failure if the
write does not succeed.

## Submitting

| Action | Effect |
|---|---|
| **Submit (sbatch)** | Submit the current file |
| **Save + Submit** | Save first, then submit |
| **Save + Run** | Save, then run the script in the terminal |

After a plain save the editor can offer to submit right away. A successful
submission reports the **Job ID**; a failure suggests checking the account,
partition, time, memory, and the script's directives, and calls out an invalid
QOS for your account specifically.

## Validation before saving

Saving a Slurm script checks it first and warns about:

- a missing shebang (for example `#!/bin/bash`)
- no `#SBATCH` directives
- leftover template placeholders (`USERNAME`, `<partition>`)
- no time limit (`#SBATCH --time` or `-t`)
- no output file (`#SBATCH --output` or `-o`)

These are warnings, not refusals — you are asked whether to save anyway. They
catch the mistakes that otherwise surface as a job that fails minutes later, or
one that runs to the partition's maximum wall time because no limit was set.

**Lint** runs the same check on demand and reports either that nothing obvious
was found or what it found. It needs a target path first.

## Find and replace

**Find** with **Find next**, and **Replace** with **Replace** and
**Replace all**.

## Keyboard shortcuts

Shortcuts apply to the active document tab.

| Shortcut | Action |
|---|---|
| `Ctrl+S` | Save the active file |
| `Ctrl+Shift+S` | Save and submit the active Slurm file |
| `Ctrl+Z` | Undo |
| `Ctrl+Y` | Redo |
| `Ctrl+X` | Cut |
| `Ctrl+C` | Copy |
| `Ctrl+V` | Paste |
| `Ctrl+A` | Select all text |
| `Ctrl+F` | Find text in the active file |
| `F3` | Find the next match |
| `Ctrl+O` | Focus the remote path field; press Enter to open the file |
| `Ctrl+W` | Close the active document tab |
| `Ctrl+Tab` | Switch to the next document tab |
| `Ctrl+Shift+Tab` | Switch to the previous document tab |
| `Page Up` / `Page Down` | Move one screen up/down |
| `End` | Move to the end of the file |

## Starting from a template

The file manager can create a new Slurm script from the **Core**, **CPU**,
**GPU**, or **MPI** template and open it here. See
[[Job Script Templates|Job-Script-Templates]].

## Editing from the command line

```bash
hpc-client-gui --profile mycluster edit /scratch/$USER/job.sh
```

This downloads the file, opens it in your local editor (`--editor`, defaulting
to `TRUBA_EDITOR` and then `EDITOR`), and uploads it back when you are done.
`--verify` checks the SHA-256 after the upload.

## Walkthrough screenshots

### Windows

1. Remote analysis.py context actions
   ![Remote analysis.py context actions](assets/windows/42-editor-context.png)

2. Script Editor opens remote analysis.py
   ![Script Editor opens remote analysis.py](assets/windows/43-editor-analysis.png)

3. Add a walkthrough comment in the editor
   ![Add a walkthrough comment in the editor](assets/windows/44-editor-edited.png)

4. Saved remote analysis.py
   ![Saved remote analysis.py](assets/windows/45-editor-saved.png)

5. New from Template shows Fluent Slurm Batch template
   ![New from Template shows Fluent Slurm Batch template](assets/windows/46-template-menu.png)

6. Lint passes with no obvious issues
   ![Lint passes with no obvious issues](assets/windows/47-editor-lint.png)

### Ubuntu (Linux)

1. Script Editor controls and empty starter tab
   ![Script Editor controls and empty starter tab](assets/linux/24-script-editor.png)

2. analysis.py loaded in Script Editor
   ![analysis.py loaded in Script Editor](assets/linux/28-analysis-loaded.png)

3. Edit analysis.py in the Script Editor
   ![Edit analysis.py in the Script Editor](assets/linux/29-analysis-edited.png)

4. Save the edited remote script
   ![Save the edited remote script](assets/linux/30-analysis-saved.png)

5. New from Template dialog
   ![New from Template dialog](assets/linux/31-new-template-options.png)

6. Lint passes without obvious issues
   ![Lint passes without obvious issues](assets/linux/32-lint-results.png)

## See also

[[Slurm Jobs|Slurm-Jobs]] · [[Remote File Manager|Remote-File-Manager]] · [[Job Script Templates|Job-Script-Templates]]
