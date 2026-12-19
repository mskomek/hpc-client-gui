# Compatibility and Support Matrix

> Türkçe: [[Compatibility-and-Support-Matrix-TR]]

Current version: **2.0.2**

Published with the v2.0.2 release.

## Platforms and packages

| Platform | Release package | Notes |
|---|---|---|
| Windows x64 | `hpc-client-gui_windows_onedir.zip` | Portable onedir package; Python is not required. |
| macOS 13+ Apple Silicon | `hpc-client-gui_macos_arm64.dmg` | Check the release security metadata for signing status; follow the Gatekeeper steps if needed. |
| macOS 13+ Intel | `hpc-client-gui_macos_x86_64.dmg` | Check the release security metadata for signing status; follow the Gatekeeper steps if needed. |
| Linux x86_64 | `hpc-client-gui-2.0.2-x86_64.AppImage` | The only published Linux package; no ARM64 artifact. |
| Source install | `pip install -e .` | Python 3.14.x and project dependencies required. |

Linux from-source use is documented for Ubuntu LTS, Fedora, and openSUSE on
x86_64. The release workflow runs the AppImage CLI smoke test on Ubuntu 24.04,
Fedora 43, and openSUSE Leap 16.0. Linux distribution compatibility checks
remain in the test scope when the published package format changes.

Linux `.deb` and Flatpak release packages are retired. See
[[Downloads and Verification|Downloads-and-Verification]] for release checksums.

## Runtime and X11 components

| Component | Packaged app | Source install |
|---|---|---|
| wxPython desktop runtime | Bundled | Installed from project dependencies (`wxPython>=4.3.1`). |
| Python | Not required for release packages | Python 3.14.x. |
| Windows X server | Bundled in the Windows release ZIP; app starts it for X11 | Install VcXsrv separately. |
| Windows X11 SSH helper | PuTTY `plink.exe` is bundled in the Windows release ZIP | Install PuTTY `plink.exe` separately. |
| Linux X11 | System OpenSSH, local X11/XWayland session and `xauth` | Same. |
| macOS X11 | XQuartz, `/opt/X11/bin/xauth`, `DISPLAY`, and system OpenSSH | Same. |

## Cluster requirements

The cluster must provide SSH access and the Slurm commands required by the
features you use. X11 also requires server-side forwarding permission and
`xauth`. Site policies, allocations, modules, and storage paths remain under
the cluster administrator's control.

## Connection and forwarding

| Scenario | Behavior |
|---|---|
| SSH key authentication | Supported. |
| Password authentication | Supported for regular connections. macOS X11 launch requires a key or agent. |
| X11 on Windows | Uses bundled PuTTY `plink.exe` and VcXsrv; no separate install is needed. |
| X11 on Linux | Uses system OpenSSH and the current local X11/XWayland session. |
| X11 on macOS | Uses system OpenSSH and XQuartz. |
| `accept-new` host-key policy | Prompts to trust and save, trust once, or cancel an unknown key; changed keys are rejected. |
| `strict` host-key policy | Rejects unknown keys; changed keys are rejected. |

## Known limits

- Slurm output parsing can vary with site-specific banners and command output.
- X11 responsiveness depends on network latency and bandwidth.
- X11 interactive-job behavior depends on the site's Slurm configuration; use
  the site's documented procedure for interactive allocations.

See [[Installation on Windows|Installation-Windows]],
[[Installation on Linux|Installation-Linux]], [[Installation on macOS|Installation-macOS]],
and [[X11 Forwarding|X11-Forwarding]].
