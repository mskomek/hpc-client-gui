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

A small "X11 test" window opens for 8 seconds. If Python reports
`No module named tkinter`, try a program from the cluster's modules instead
(`module avail`, then `module load ...`).

## Windows: built-in X server

The Windows build includes its own X server (VcXsrv 21.1.16.1). You do not
have to install or start anything. The application starts it when an X11
session needs it and closes it when the application exits.

- The application connects to it on `127.0.0.1`, and it accepts only
  programs that have the application's secret cookie. It is never started
  with access control off (`-ac`). Windows may ask once whether VcXsrv may use
  the network; allowing private networks only is enough.
- When a program's window should open but nothing appears, use **X11 setup
  guide…** in the connection dialog. It shows the X server's state and the next step.

## Linux and macOS: your own X server

On Linux the application uses your desktop session's X server (`DISPLAY` must
be set) and `xauth`. On macOS install XQuartz, log out and back in, then
connect. Nothing is downloaded automatically.

## Restricted or trusted X11

- **Restricted** (default, like `ssh -X`): remote programs cannot take
  screenshots of other windows or read other programs' keystrokes. Most
  programs work in this mode.
- **Trusted** (like `ssh -Y`): tick **Trusted X11 (like ssh -Y)** in the profile. Use it
  only when a program does not work in restricted mode, because trusted
  programs can read other windows and keystrokes.

If restricted mode cannot be set up, X11 stays off for that session. It never
falls back to trusted mode on its own.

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

## See also

[[Terminal and Remote Commands|Terminal-and-Remote-Commands]] · [[Settings Reference|Settings-Reference]] · [[Troubleshooting|Troubleshooting]]
