# X11 Forwarding

> Türkçe: [[X11-Forwarding-TR]]

X11 forwarding shows a remote **graphical** program on your own screen, for
example MATLAB or ParaView. You do **not** need it for batch jobs, terminal
work, file transfers or job management. Leaving it off costs nothing.

X11 works inside the normal terminal session, the way MobaXterm does it. There
is no separate X11 tab: you tick X11 in the connection profile, connect, and
then type the graphical program's command in the terminal.

## Step by step

1. Open the connection profile and tick **Enable X11 forwarding (for GUI apps)**.
2. Connect. The terminal shows a status line, for example
   `[X11] Ready (restricted)`.
3. Type a graphical program in the terminal, for example `xclock`. Its window
   opens on your desktop.

## Testing that it works

Check the connection first:

```bash
echo $DISPLAY
```

This should print something like `localhost:10.0`. If it prints nothing,
forwarding was not set up; see the terminal's `[X11]` line for the reason.

Then open a test window. The classic test is:

```bash
xclock
```

Many clusters do not install small X tools such as `xclock` or `xeyes`; then
the terminal prints `xclock: command not found`. That does **not** mean X11 is
broken. Use Python instead, which is almost always installed:

```bash
python3 -c "import tkinter as t; r=t.Tk(); r.title('X11 test'); t.Label(r,text='X11 works',padx=40,pady=30).pack(); r.after(8000,r.destroy); r.mainloop()"
```

A small "X11 test" window opens for 8 seconds. On the 2.0.1 walkthrough,
`xclock` opened successfully on both Windows and Ubuntu. The Windows lab host
reported `xeyes: command not found`; if `xclock` or `xeyes` is missing, ask your
cluster administrator or use the Python tkinter test above. On Ubuntu, `xeyes`
was present but failed because the remote host lacked the `XInputExtension`.
Without forwarding, the terminal showed
`Error: Can't open display:`; with forwarding it showed
`[X11] Ready (restricted)`. Ubuntu's `xeyes` attempt failed because the remote
host lacked the `XInputExtension`; a working `xclock` is a useful separate check.

## Known issue in 2.0.0 and 2.0.1

In versions 2.0.0 and 2.0.1 a forwarded X11 window closes by itself about five
seconds after it opens, and the terminal prints
`X connection to localhost:10.0 broken (explicit kill or server shutdown).`
This is a defect in the app's X11 bridge, not in your setup or on the cluster.
Install a newer release when one is available (Help → Check for Updates).

## Windows: install the X11 helpers

The 2.0.1 Windows ZIP contains neither VcXsrv nor PuTTY `plink.exe` (only their
license texts). Install both separately. The regular VcXsrv installer from
[the latest release](https://github.com/marchaesen/vcxsrv/releases/latest)
uses `C:\Program Files\VcXsrv\`, which the app detects automatically.
Without admin rights, use the no-admin installer and add its folder to your
user `PATH` or put it under `%LOCALAPPDATA%\Programs\VcXsrv\`. Install the
64-bit PuTTY MSI from [the official PuTTY page](https://www.chiark.greenend.org.uk/~sgtatham/putty/latest.html)
for `C:\Program Files\PuTTY\plink.exe` on `PATH`; without admin rights,
extract the official `putty.zip` and add its folder to your user `PATH`.

The app starts VcXsrv itself when needed and can close the process it started
on exit. Do not start XLaunch. The in-app guide may display “Built in. Nothing
to install.” even when it has detected a separately installed VcXsrv; its
status/source text identifies the installation. Windows may ask once whether
VcXsrv may use the network; allowing private networks only is enough.

- The application connects to it on `127.0.0.1`, and it accepts only
  programs that have the application's secret cookie. It is never started
  with access control off (`-ac`). Windows may ask once whether VcXsrv may use
  the network; allowing private networks only is enough.
- When a program's window should open but nothing appears, use **X11 setup
  guide…** in the connection dialog. It shows the X server's state and the next step.

## Linux: desktop X server

Linux uses the system OpenSSH client and your desktop's X server. An X11 or
XWayland desktop session must provide `DISPLAY`, and `xauth` must be available
locally. No X server is downloaded by the app.

## macOS: XQuartz

Install XQuartz, log out and back in, then connect. The app uses system OpenSSH
and expects `/opt/X11/bin/xauth` and a valid `DISPLAY`. It does not install or
manage XQuartz. macOS X11 requires an SSH key or agent; password-only
authentication is not supported for starting the X11 command.

## Restricted or trusted X11

- **Restricted** (default, like `ssh -X`): remote programs cannot take
  screenshots of other windows or read other programs' keystrokes. Most
  programs work in this mode.
- **Trusted** (like `ssh -Y`): tick **Trusted X11 (like ssh -Y)** in the profile. Use it
  only when a program does not work in restricted mode, because trusted
  programs can read other windows and keystrokes.

If restricted mode cannot be set up, X11 stays off for that session. It never
falls back to trusted mode on its own. On the cluster, `xauth` must also be
installed and the SSH server must permit X11 forwarding.

## Clipboard

On Windows, sharing the clipboard with X programs is **off by default**: while
it is on, remote programs can read the Windows clipboard, even in restricted
mode. Turn it on in Settings, under Connection, if you need copy and paste
between Windows and X programs. The change applies at the next connection once
no X11 session is open.

## Performance

X11 speed depends on the network. Heavy 3D programs can be slow, and no
client setting can make up for a slow link. For long interactive work, ask
whether your site offers a remote desktop or a web-based alternative.

## Walkthrough screenshots

### Windows

1. Official VcXsrv release page
   ![Official VcXsrv release page](assets/windows/63-vcxsrv-download-page.png)

2. VcXsrv no-admin package selected
   ![VcXsrv no-admin package selected](assets/windows/64-vcxsrv-noadmin-download.png)

3. VcXsrv installer options
   ![VcXsrv installer options](assets/windows/67-vcxsrv-noadmin-installer.png)

4. VcXsrv install location
   ![VcXsrv install location](assets/windows/68-vcxsrv-install-location.png)

5. New PowerShell session resolves the portable plink.exe path
   ![New PowerShell session resolves the portable plink.exe path](assets/windows/134-new-terminal-plink-found.png)

6. X11 guide finds installed VcXsrv and explains server startup
   ![X11 guide finds installed VcXsrv and explains server startup](assets/windows/141-x11-guide-ready.png)

7. Advanced profile settings include X11 forwarding and Trusted X11
   ![Advanced profile settings include X11 forwarding and Trusted X11](assets/windows/60-profile-x11-advanced.png)

8. Enable X11 forwarding for the connection
   ![Enable X11 forwarding for the connection](assets/windows/72-enable-x11-profile.png)

9. Trusted X11 option and its security warning
   ![Trusted X11 option and its security warning](assets/windows/73-trusted-x11-warning.png)

10. Restricted X11 connection is ready in the embedded terminal
   ![Restricted X11 connection is ready in the embedded terminal](assets/windows/142-connect-x11-with-plink.png)

11. xclock opens an X window beside the app; closing it breaks the display connection
   ![xclock opens an X window beside the app; closing it breaks the display connection](assets/windows/145-xclock-error.png)

12. The cluster reports that xeyes is not installed
   ![The cluster reports that xeyes is not installed](assets/windows/144-xeyes-run.png)

13. xeyes without X11 reports that the display cannot open
   ![xeyes without X11 reports that the display cannot open](assets/windows/87-xeyes-without-x11.png)

### Ubuntu (Linux)

1. X11 disabled by default for this profile
   ![X11 disabled by default for this profile](assets/linux/65-profile-x11-controls.png)

2. Enable X11 forwarding for the profile
   ![Enable X11 forwarding for the profile](assets/linux/66-profile-x11-enabled.png)

3. X11 setup guide reports local X server status
   ![X11 setup guide reports local X server status](assets/linux/67-x11-setup-guide.png)

4. Cluster requirements in X11 setup guide
   ![Cluster requirements in X11 setup guide](assets/linux/68-x11-setup-report.png)

5. X11 use steps and performance note
   ![X11 use steps and performance note](assets/linux/69-x11-setup-instructions.png)

6. Reconnect with X11 enabled
   ![Reconnect with X11 enabled](assets/linux/75-connected-with-x11.png)

7. xclock window appears on the desktop
   ![xclock window appears on the desktop](assets/linux/77-xclock-x11-error.png)

8. xeyes fails without profile X11 forwarding
   ![xeyes fails without profile X11 forwarding](assets/linux/117-xeyes-without-x11.png)

9. xeyes fails despite X11 Ready status
   ![xeyes fails despite X11 Ready status](assets/linux/76-xeyes-with-x11.png)

## See also

[[Terminal and Remote Commands|Terminal-and-Remote-Commands]] · [[Settings Reference|Settings-Reference]] · [[Troubleshooting|Troubleshooting]]
