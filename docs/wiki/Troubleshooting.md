# Troubleshooting

> Türkçe: [[Troubleshooting-TR]]

Organized by what you observe. In every case, `~/.truba_slurm_gui/app.log` has
the detail — see [[Logs and Diagnostics|Logs-and-Diagnostics]].

## The application will not start

**On Ubuntu 24.04, the AppImage reports a FUSE error or will not launch.**
Check `dpkg-query -W libfuse2t64`; if it is missing, run
`sudo apt install libfuse2t64`, then make the AppImage executable with
`chmod +x <file>.AppImage`. Also verify the `.sha256` sidecar. If GNOME asks to
unlock its login keyring, Cancel leaves it locked for this session; it is not an
AppImage launch failure. A key-file connection can still proceed.

See [[Installation on Linux|Installation-Linux]].

**On Windows, nothing happens when you double-click the executable.** Make sure
you extracted the ZIP rather than running from inside the ZIP viewer, and check
whether antivirus or an application-control policy blocked it. See
[[Installation on Windows|Installation-Windows]].

**It started once and now fails after an upgrade or downgrade.** An older build
may not understand configuration written by a newer one. Move
`~/.truba_slurm_gui/config.json` aside and let the application recreate it —
you will need to re-enter your profiles.

**Windows X11 repeatedly relaunches the app.** Version 2.0.1 fixes this when
the application folder path contains spaces. Update to 2.0.1.

**An X11 window closes after about five seconds.** This is a known defect of
versions 2.0.0 and 2.0.1; see [[X11 Forwarding|X11-Forwarding]], section “Known issue in 2.0.0 and 2.0.1”.

## Connection fails

Start with the diagnostics, which separate local problems from remote ones:

```bash
hpc-client-gui doctor environment
hpc-client-gui --profile mycluster doctor connection
```

**Exit code 3.** The session could not be opened or authenticated. Check the
hostname, port, username, and whether your key path is correct. A profile name
that does not exist also produces exit `3` when it is requested for a
connection.

**Exit code 124.** The operation timed out. Raise `--timeout`, and check
whether you can reach the host at all from this network — a VPN requirement is
a common cause.

**Authentication fails with a key that works elsewhere.** Confirm the key path
in the profile points at the private key, and that the cluster has the matching
public key. Some sites require the key to be registered separately.

## An unknown or changed host key

**Unknown key.** Under the `accept-new` policy you are asked to trust and save,
trust once, or cancel. Trusting saves the key to
`~/.truba_slurm_gui/known_hosts`. Under `strict` the connection is rejected
instead.

**Changed key.** This is always rejected, under either policy. Do not delete
the `known_hosts` entry to silence it and do not switch to a laxer policy as a
workaround — both remove the only check you have. Verify the new fingerprint
with your cluster's administrators through a channel other than the connection
itself, then update the entry once you know the change is legitimate.

## A command-line command refuses to run

**"Remote CLI access is disabled."** Open **Menu → Settings → Connection and X11**,
enable **Allow external CLI access to remote commands**, then edit the profile
and enable **Allow this connection to be used from the CLI**. The gate is off by
default so other local processes cannot use saved profiles to access remote
resources without your opt-in. See [[CLI Guide|CLI-Guide]].

**Exit code 2 on a delete, submit, or cancel.** The command requires explicit
confirmation. Add `--yes`. See [[CLI Guide|CLI-Guide]].

## Transfers

**A large transfer was interrupted.** Restart it with `--if-exists resume`, or
choose resume in the conflict dialog. See [[File Transfers|File-Transfers]].

**You want certainty that a file arrived intact.** Use `--verify`, which checks
SHA-256 after the transfer, or compare `files checksum` against a local hash.

## Slurm output looks wrong or empty

Slurm output parsing varies with site customization, and login banners or
warnings mixed into command output can degrade it. The application is written
to fail softly and log the details rather than guess. Compare against the raw
command:

```bash
hpc-client-gui --profile mycluster sh -- squeue -u $USER
```

If the raw output looks right but the parsed view does not, the log entry for
that operation is what to attach to an issue.

## X11 applications do not appear

**`DISPLAY` is empty in the remote terminal.** X11 was not established for that
profile/session, or the cluster rejected forwarding. Check the `[X11]` status
line, enable X11 in the profile, and confirm the site permits SSH X11
forwarding.

**`Error: Can't open display:` or no window appears.** On Windows 2.0.1,
install PuTTY's `plink.exe` and VcXsrv separately; the app's X11 setup guide
reports whether they are detected. On Linux, confirm system OpenSSH, local
`DISPLAY`, and `xauth`; on macOS confirm XQuartz, `/opt/X11/bin/xauth`, and
`DISPLAY`. The cluster also needs `xauth` and permission for X11 forwarding.

**Restricted X11 setup fails.** The app does not silently switch to trusted
forwarding. Enable Trusted X11 in the profile only if the program requires it
and you trust that remote program.

**Everything connects but the window is slow.** X11 responsiveness depends
heavily on network quality; there is no client-side setting that compensates
for a high-latency link. See [[X11 Forwarding|X11-Forwarding]].

## Still stuck

**Help Center search shows an error in 2.0.1.** Use the matching wiki page
directly; the in-app X11 search may fail to find a packaged help document.

Export a diagnostic bundle, read it, and attach it to an issue. For anything
with security impact use the private reporting channel instead. See
[[Crash Reports and Send Logs|Crash-Reports-and-Send-Logs]] and
[[Security Model|Security-Model]].

## Walkthrough screenshots

### Windows

1. xeyes without X11 reports that the display cannot open
   ![xeyes without X11 reports that the display cannot open](assets/windows/87-xeyes-without-x11.png)

2. Startup diagnostics record the missing PuTTY and VcXsrv executables
   ![Startup diagnostics record the missing PuTTY and VcXsrv executables](assets/windows/124-plink-missing-logs.png)

3. The cluster reports that xeyes is not installed
   ![The cluster reports that xeyes is not installed](assets/windows/144-xeyes-run.png)

4. Global external CLI access is enabled
   ![Global external CLI access is enabled](assets/windows/90-cli-access-setting.png)

### Ubuntu (Linux)

1. Ubuntu FUSE package status
   ![Ubuntu FUSE package status](assets/linux/124-libfuse-package-status.png)

2. xeyes fails without profile X11 forwarding
   ![xeyes fails without profile X11 forwarding](assets/linux/117-xeyes-without-x11.png)

3. xeyes fails despite X11 Ready status
   ![xeyes fails despite X11 Ready status](assets/linux/76-xeyes-with-x11.png)

4. CLI connection check blocked by access setting
   ![CLI connection check blocked by access setting](assets/linux/87-cli-doctor-connection.png)

5. Locked GNOME keyring prompt
   ![Locked GNOME keyring prompt](assets/linux/116-keyring-cancel.png)
