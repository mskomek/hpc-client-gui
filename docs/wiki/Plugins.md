# Plugins

> Türkçe: [[Plugins-TR]]

The Plugin Manager installs packages from the official
[`mskomek/hpc-client-gui-plugins`](https://github.com/mskomek/hpc-client-gui-plugins)
registry. Open it from the **Plugins** menu.

## Browse and install

1. Choose **Browse & Install...** to open the Discover tab.
2. Select a compatible plugin card and review its publisher, version,
   capabilities, license, and required app version in **Details**.
3. Choose the install action and confirm. The app downloads only the declared
   package files, checks their SHA-256 values, and activates the package.

The registry status is **Online**, **Cached**, or **Offline**. Cached means the
last known-good catalog is being used; without a cached catalog the manager
shows Offline. Plugin updates are never installed automatically.

## Enable, disable, update, and remove

Choose **Manage Installed...** to open Installed. There you can enable or
disable a plugin, choose among installed versions, roll back to an older
version, or remove it. Disabling a plugin leaves its files installed but stops
its profiles, templates, lint rules, and tools from loading. Updating is an
explicit action under **Check for Plugin Updates...**. Rollback keeps installed
versions; failed validation preserves the previously active version.

Plugins do not silently rewrite saved connection profiles. A profile keeps
the settings snapshot copied when it was created or updated.

## What plugins provide

- Cluster-profile plugins add site paths and scheduler settings to connection
  templates.
- Job-template plugins add choices to **New from Template...** in the editor.
- Lint-rule plugins add declarative checks to the editor's **Lint** action.

Regular provider and template packages are declarative data; they do not
execute Python, scripts, or downloaded binaries. Manifests and files are
SHA-256 checked on install and again when loaded. A failed plugin is skipped
without removing other healthy plugins.

## ANSYS Fluent journals and linting

The app has an approved trusted-tool integration for **ANSYS Script & Journal
Linter** (`org.hpcclient.ansyslint`). After installing its compatible registry
package, open it from the Installed card's **Open tool** action. It checks
Fluent TUI/Scheme journals and other supported Ansys script
formats offline. In the Script Editor, **Lint** applies installed declarative
lint rules to the open script. The trusted tool is not executed at install
time; the app verifies its declared files before loading it. Findings are
heuristic guidance; review them against the Ansys version you use. The tool is
unofficial and is not endorsed by ANSYS.

## Request a plugin

Use **Request a plugin** in the Plugin Manager to request a cluster profile,
solver template, or lint pack. Report application bugs in the
[application issue tracker](https://github.com/mskomek/hpc-client-gui/issues/new/choose);
send plugin requests or content corrections to the
[plugin repository](https://github.com/mskomek/hpc-client-gui-plugins/issues/new/choose).

## Walkthrough screenshots

### Windows

1. Plugins menu includes Plugin Manager and ANSYS Fluent Tools
   ![Plugins menu includes Plugin Manager and ANSYS Fluent Tools](assets/windows/50-plugins-menu.png)

2. Online Plugin Manager lists Fluent and TRUBA plugins
   ![Online Plugin Manager lists Fluent and TRUBA plugins](assets/windows/51-plugin-manager.png)

3. Fluent plugin details identify official registry and capabilities
   ![Fluent plugin details identify official registry and capabilities](assets/windows/52-plugin-details.png)

4. Plugin Manager offers Enable after disabling Fluent
   ![Plugin Manager offers Enable after disabling Fluent](assets/windows/53-plugin-disabled.png)

5. Fluent plugin enabled again
   ![Fluent plugin enabled again](assets/windows/54-plugin-enabled.png)

### Ubuntu (Linux)

1. Plugins menu actions
   ![Plugins menu actions](assets/linux/34-plugins-menu.png)

2. Plugin Manager list and online status
   ![Plugin Manager list and online status](assets/linux/35-plugin-manager.png)

3. ANSYS Fluent Tools installed and enabled
   ![ANSYS Fluent Tools installed and enabled](assets/linux/36-plugin-selected.png)

4. Plugin Manager Discover filter
   ![Plugin Manager Discover filter](assets/linux/37-plugin-discover-menu.png)

5. Disable ANSYS Fluent Tools
   ![Disable ANSYS Fluent Tools](assets/linux/38-plugin-disabled.png)

6. Enable ANSYS Fluent Tools
   ![Enable ANSYS Fluent Tools](assets/linux/39-plugin-enabled.png)

7. Fluent plugin adds journal lint and new job tools
   ![Fluent plugin adds journal lint and new job tools](assets/linux/40-plugin-tools-menu.png)

## See also

[[Script Editor|Script-Editor]] · [[Settings Reference|Settings-Reference]]
