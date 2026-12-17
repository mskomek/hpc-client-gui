# Interface Language and i18n

> Türkçe: [[Interface-Language-and-i18n-TR]]

The application ships in **Turkish** and **English**. Both are complete: every
user-visible string exists in both, and CI fails if that stops being true.

## Choosing a language

Choose **Language → English** or **Language → Türkçe** from the main menu. The
choice takes effect immediately — open windows re-translate without a restart.

Your choice is stored in `~/.truba_slurm_gui/language.json` and reused on the
next start. On first run, when nothing is stored yet, the application follows
your operating system's locale: a Turkish locale gives Turkish, anything else
gives English.

If the language file cannot be written, the application keeps running in the
selected language for this session rather than failing — the choice simply is
not remembered.

## Where the strings live

Translations are JSON catalogs at `src/hpc_gui/i18n/tr.json` and
`src/hpc_gui/i18n/en.json`, keyed by dotted names (`settings.dialog_title`,
`transfer.conflict_overwrite`). Code looks up keys rather than embedding text,
which is what makes switching languages at runtime possible.

## What is not translated

Commands, flags, file paths, exit codes, and identifiers stay as they are in
both languages — `sbatch` is `sbatch` everywhere. Output that comes from the
cluster (Slurm messages, shell output, remote errors) arrives in whatever
language the cluster produces and is shown unchanged.

That includes the command-line interface: its help text, option names, and
error messages are English, and its exit codes are the contract automation
should rely on. See [[CLI Guide|CLI-Guide]].

## For contributors

Turkish and English resources are updated **together**. `scripts/check_i18n.py`
is a blocking CI gate and fails on:

- a key present in one catalog but missing from the other,
- hardcoded user-visible text in the interface code instead of a catalog key,
- a reference to a translation key that does not exist in both catalogs.

Adding an English-only string will fail CI. See [[Contributing|Contributing]]
and [[Testing and CI|Testing-and-CI]].

The same rule applies to this wiki: every English page has a Turkish
counterpart, enforced by `scripts/check_wiki.py`.

## Additional languages

Only Turkish and English are supported today. Adding another language means a
new catalog with full key coverage plus a translated wiki mirror — a
substantial contribution rather than a configuration change.

## Walkthrough screenshots

### Windows

1. Language menu offers English and Türkçe
   ![Language menu offers English and Türkçe](assets/windows/95-language-menu.png)

2. Main window in Turkish
   ![Main window in Turkish](assets/windows/96-main-tr.png)

3. Files tab in Turkish
   ![Files tab in Turkish](assets/windows/97-files-tr.png)

4. Jobs tab in Turkish
   ![Jobs tab in Turkish](assets/windows/98-jobs-tr.png)

5. Terminal tab in Turkish
   ![Terminal tab in Turkish](assets/windows/99-terminal-tr.png)

6. Connection profile editor in Turkish
   ![Connection profile editor in Turkish](assets/windows/100-profile-tr.png)

7. Settings dialog in Turkish
   ![Settings dialog in Turkish](assets/windows/103-settings-tr.png)

8. Plugin Manager in Turkish
   ![Plugin Manager in Turkish](assets/windows/105-plugin-manager-tr.png)

### Ubuntu (Linux)

1. Main window in Turkish
   ![Main window in Turkish](assets/linux/108-main-window-tr.png)

2. Connection profile dialog in Turkish
   ![Connection profile dialog in Turkish](assets/linux/109-connection-profile-dialog-tr.png)

3. Files tab in Turkish
   ![Files tab in Turkish](assets/linux/110-files-tr.png)

4. Jobs view in Turkish
   ![Jobs view in Turkish](assets/linux/111-jobs-tr.png)

5. Terminal controls in Turkish
   ![Terminal controls in Turkish](assets/linux/112-terminal-tr.png)

6. Settings first screen in Turkish
   ![Settings first screen in Turkish](assets/linux/113-settings-tr.png)

7. Plugin Manager in Turkish
   ![Plugin Manager in Turkish](assets/linux/114-plugin-manager-tr.png)

8. X11 setup guide in Turkish
   ![X11 setup guide in Turkish](assets/linux/115-x11-setup-dialog-tr.png)

## See also

[[Settings Reference|Settings-Reference]] · [[Contributing|Contributing]] · [[Glossary|Glossary]]
