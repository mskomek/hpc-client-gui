# Upgrading and Uninstalling

> Türkçe: [[Upgrading-and-Uninstalling-TR]]

User data is stored separately from the application. See
[[Where Files Are Stored|Where-Files-Are-Stored]] before removing anything.

## Updating

**Windows onedir ZIP:** the app can check for and install a verified update
in-app. The update window shows the version change and file-count progress,
then restarts the app. If installation fails, it reports the failure and
restores the previous version. The 2.0.1 release fixed an update restart problem when the app folder path contains spaces; v2.0.2 is the current release. Manual fallback: download the new ZIP, extract it
to a new folder, and launch the included EXE. Keep the old folder until the new
version starts successfully.

**Linux AppImage:** the app can install a verified update in-app when the
AppImage's containing directory is writable. The updater replaces the file,
starts it, and restores the previous file if startup fails. Otherwise download
and verify the new AppImage manually, make it executable, and replace or keep
it alongside the old file.

**macOS DMG:** Check the current release security metadata for signing status. If a manual install is needed, download the matching CPU architecture DMG, verify it, then replace the app in Applications and follow the Gatekeeper steps. The app's automatic macOS installer is available only for a signed update that passes signature and Gatekeeper checks.

**Source or pip environment:** update the checkout, activate the same virtual
environment, and reinstall with `pip install -e .` (or `pip install -e .[test]`
if you also need development dependencies).

## Downgrading

Install the older platform package or source revision. Configuration is shared
between versions; if an older release cannot use it, quit the app and back up
then move `config.json` from the data folder. Recreate profiles as needed.

## Uninstalling

1. Quit the app.
2. On Windows, remove the extracted program folder, for example
   `C:\Users\<you>\Apps\HPC Client GUI`. On Linux, move the selected
   versioned AppImage (for example the file under `~/Applications/`) to Trash.
   On macOS, remove the app bundle; for a source install, remove the virtual
   environment and checkout.
3. To remove all local data, remove the platform's data and log folders listed
   in [[Where Files Are Stored|Where-Files-Are-Stored]]. This also removes
   profiles, trusted host keys, plugins, caches, history, and logs.

The Ubuntu screenshot shows the separate 2.0.0 test copy moved to Trash; the
walkthrough documents the earlier 2.0.1 AppImage release. Copy out any profiles or files you
want to retain before deleting user data.

The screenshots below document the historical update walkthrough to v2.0.1; version labels in them show what was current at the time. The current release is v2.0.2.

## Walkthrough screenshots

### Windows

1. Launching the separate v2.0.0 copy presents an update offer
   ![Launching the separate v2.0.0 copy presents an update offer](assets/windows/110-v200-start.png)

2. The updater begins downloading v2.0.1
   ![The updater begins downloading v2.0.1](assets/windows/111-v200-update-progress.png)

3. The update package is downloaded and verified
   ![The update package is downloaded and verified](assets/windows/112-v200-update-progress.png)

4. After the update the test copy restarts at the Welcome screen
   ![After the update the test copy restarts at the Welcome screen](assets/windows/114-v200-restart-state.png)

5. About confirms version 2.0.1
   ![About confirms version 2.0.1](assets/windows/116-post-update-about.png)

6. Update check reported v2.0.1 as latest at the time
   ![Update check reports the latest version is v2.0.1](assets/windows/118-current-updates.png)

7. Extracted application files in path with spaces
   ![Extracted application files in path with spaces](assets/windows/10-extracted-folder.png)

### Ubuntu (Linux)

1. Updater confirms 2.0.1 was current at the time
   ![Updater confirms 2.0.1 is current](assets/linux/103-update-check-current.png)

2. v2.0.0 offers update to v2.0.1
   ![v2.0.0 offers update to v2.0.1](assets/linux/104-update-offer-2-0-0.png)

3. Update package download progress
   ![Update package download progress](assets/linux/105-update-progress.png)

4. Update package downloaded and verified
   ![Update package downloaded and verified](assets/linux/106-update-ready-verified.png)

5. About confirms the restarted app is 2.0.1
   ![About confirms the restarted app is 2.0.1](assets/linux/107-update-about-new-version.png)

6. Applications folder contains AppImage and checksum
   ![Applications folder contains AppImage and checksum](assets/linux/120-applications-folder.png)

7. Separate test-copy folder selected for removal
   ![Separate test-copy folder selected for removal](assets/linux/121-test-copy-uninstall-target.png)

8. Test-copy folder moved to Trash
   ![Test-copy folder moved to Trash](assets/linux/122-uninstall-test-copy-removed.png)

## See also

[[Installation on Windows|Installation-Windows]] · [[Installation on Linux|Installation-Linux]] · [[Installation on macOS|Installation-macOS]]
