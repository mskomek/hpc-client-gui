# GUI Feature Guide

> Türkçe: [[GUI-Feature-Guide-TR]]

Version 2.0.2 uses wxPython for its desktop interface. The main workspace
provides connection profiles, terminal, remote files, jobs and outputs, a script
editor, plugin management, settings, help and diagnostics.

## Connections and terminal

Create or edit a saved SSH profile, choose key or password authentication, and
connect. The terminal runs remote commands in the connected session. Optional
X11 forwarding lets remote graphical programs open in the local desktop; see
[[Connecting and Profiles|Connecting-and-Profiles]] and
[[X11 Forwarding|X11-Forwarding]].

## Files and transfers

The Files view browses local and remote directories, supports file operations,
and opens remote files in a local editor. Transfers support Auto, ASCII, and
Binary modes, conflict handling, optional verification, and configured
parallelism. Auto converts line endings for known text extensions; Binary
preserves bytes. See [[Remote File Manager|Remote-File-Manager]] and
[[File Transfers|File-Transfers]].

## Jobs and outputs

The Jobs view lists and refreshes Slurm state, submits scripts, and supports
job actions. Output views can follow stdout and stderr and be arranged in the
available tabs or windows. Available refresh and follow preferences are listed
in [[Settings Reference|Settings-Reference]].

## Script editor and plugins

The script editor supports remote and local files, tabs, templates, and lint
when a compatible linter is installed. Declarative plugins supply cluster
profiles, job templates, and lint rules; the ANSYS lint tool is an approved
trusted tool. See [[Script Editor|Script-Editor]] and [[Plugins|Plugins]].

## Updates and help

The application menu includes update checking, Help Center, quick tour, sending
logs/diagnostics, and About. Windows and writable Linux AppImage installs can
apply verified updates in-app; macOS updates direct users to a manual install
because its DMGs are unsigned and not notarized. See
[[Upgrading and Uninstalling|Upgrading-and-Uninstalling]].

## See also

[[Settings Reference|Settings-Reference]] · [[Troubleshooting|Troubleshooting]]
