# Where Files Are Stored

> Türkçe: [[Where-Files-Are-Stored-TR]]

The app stores user data outside the Windows and Linux application packages, so
replacing the app does not remove profiles or preferences.

| Data | Windows | Linux | macOS |
|---|---|---|---|
| Configuration, profiles, host keys, history, plugin data, helper downloads, update staging | `C:\Users\<you>\.truba_slurm_gui\` | `~/.truba_slurm_gui/` | `~/Library/Application Support/HPC Client GUI/` |
| Application logs | `C:\Users\<you>\.truba_slurm_gui\` | `~/.truba_slurm_gui/` | `~/Library/Logs/HPC Client GUI/` |
| Plugins and registry cache | `plugins/` and `plugins/cache/` under the data folder | same | same, under Application Support |
| Profile and application settings | `config.json` in the data folder | same | same |
| Crash record and next-start flag | `crash.log` in the log folder; `crash_flag.json` marks an unhandled crash | same | same |
| Other local state | `language.json`, `known_hosts`, history files, and `transfer_journal.jsonl` in the data folder | same | same |
| Windows helper files | `third_party/` in the data folder | — | X11 system components are managed outside the app |
| Downloaded update packages and helper state | `updates/` in the data folder | same | same |

Use **Help → Send Logs / Diagnostics**, then **Open Folder** on the Logs tab to
open this directory. **Copy Path** copies the full `app.log` path. The
`.truba_slurm_gui` name is retained for compatibility. On first macOS use,
recognized files may be copied from that legacy directory into Application
Support; the old directory is not deleted. On POSIX systems the app restricts
its data directory permissions to the current user.

Saved connection passwords are stored by platform: macOS Keychain holds the
password and `config.json` stores its opaque reference; Windows stores a
DPAPI-protected value in the profile; Linux stores an app-encrypted value in
the profile and asks for the master password when it is needed. Plaintext
passwords are not written to the profile. Passwords typed for a one-time
connection are transient. SSH private keys remain files at the path you
selected; the app does not copy a private key into profiles. Review
[[Data and Privacy|Data-and-Privacy]] and [[Security Model|Security-Model]]
for details.

## Portable and source use

The Windows ZIP is portable as an application folder, but its user data remains
in the per-user data location above. The Linux AppImage also keeps user data
there. A source checkout uses the same locations unless
`HPC_GUI_CONFIG_ROOT` is set to an alternate per-run data root.

## Full data removal

Quit the app, preserve any data you need, then remove the applicable application
data and log directories from the table. This removes configuration, profiles,
trusted host keys, plugin installations, caches and local logs.

## Walkthrough screenshots

### Windows

1. App data folder contains logs, settings, plugins and X11 data
   ![App data folder contains logs, settings, plugins and X11 data](assets/windows/109-user-data-folder.png)

### Ubuntu (Linux)

1. App data folder with settings, logs and plugins
   ![App data folder with settings, logs and plugins](assets/linux/99-app-data-folder.png)

## See also

[[Upgrading and Uninstalling|Upgrading-and-Uninstalling]] · [[Logs and Diagnostics|Logs-and-Diagnostics]] · [[Plugins|Plugins]]
