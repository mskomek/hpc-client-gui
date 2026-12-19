# Downloads and Verification

> Türkçe: [[Downloads-and-Verification-TR]]

The [v2.0.2 release page](https://github.com/mskomek/hpc-client-gui/releases/tag/v2.0.2) lists Windows, Linux, and macOS artifacts and their `.sha256` sidecars.
Choose the artifact for your operating system and CPU:

| Platform | Asset |
|---|---|
| Windows x64 | `hpc-client-gui_windows_onedir.zip` |
| Linux x86_64 | `hpc-client-gui-2.0.2-x86_64.AppImage` |
| macOS Apple Silicon | `hpc-client-gui_macos_arm64.dmg` |
| macOS Intel | `hpc-client-gui_macos_x86_64.dmg` |

Each application artifact has a `.sha256` sidecar. Download both files from
the same release, then verify before opening:

```powershell
Get-FileHash .\hpc-client-gui_windows_onedir.zip -Algorithm SHA256
```

Compare the printed hash with the value in the ZIP's `.sha256` file. On Linux
or macOS, use the matching command:

```bash
sha256sum -c hpc-client-gui-2.0.2-x86_64.AppImage.sha256
```

macOS sidecars can be checked with `shasum -a 256 -c <filename>.sha256`.
The expected filename in a sidecar must match the downloaded file; if it does
not, verify the digest manually. A matching digest detects transfer or file
integrity errors; use the release's provenance and security metadata when you
also need to assess origin and signing status.

Other release files include `MANIFEST.json` (artifact inventory and hashes),
`SBOM.cdx.json` (software bill of materials), `UPDATE_METADATA.json` and
`RELEASE_SECURITY.json`, release notes, changelog, licenses, and smoke reports.
Check the release page security metadata for macOS signing status. A checksum does not
make a DMG Apple-signed. See [[Installation on macOS|Installation-macOS]].

## Walkthrough screenshots

### Windows

1. Latest release header and release notes
   ![Latest release header and release notes](assets/windows/03-release-header.png)

2. GitHub release page with expanded Assets list
   ![GitHub release page with expanded Assets list](assets/windows/01-release-assets.png)

3. Windows package downloaded from the release
   ![Windows package downloaded from the release](assets/windows/04-download-windows.png)

4. SHA-256 sidecar downloaded
   ![SHA-256 sidecar downloaded](assets/windows/05-download-sha256.png)

5. PowerShell SHA-256 check matches the release sidecar
   ![PowerShell SHA-256 check matches the release sidecar](assets/windows/06-checksum-evidence.png)

### Ubuntu (Linux)

1. Official GitHub latest release page
   ![Official GitHub latest release page](assets/linux/100-release-latest-page.png)

2. Expanded release assets for Ubuntu AppImage
   ![Expanded release assets for Ubuntu AppImage](assets/linux/101-release-assets-list.png)

3. chmod and checksum verification succeed
   ![chmod and checksum verification succeed](assets/linux/123-checksum-verify-cli.png)

## See also

[[Quick Start|Quick-Start]] · [[Compatibility and Support Matrix|Compatibility-and-Support-Matrix]]
