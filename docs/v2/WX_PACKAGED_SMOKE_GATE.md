# Packaged wx Smoke Gate

Run from the unpacked wheel or packaged application environment:

```text
python scripts/wx_packaged_smoke.py
```

The JSON report must contain `wx-packaged-smoke/2` and `PASS` for process
start, wx runtime, main-frame creation, real terminal readback, packaged
files/editor/jobs/plugin/ANSYS/diagnostics-updater surface imports, clean
shutdown, source identity, and artifact integrity. It records the full build
commit as provenance, a fingerprint of committed package inputs, the relative
artifact path, and the artifact SHA-256. The removal gate checks that current
package inputs still match the fingerprint and that the artifact bytes still
match the recorded hash. A documentation-only commit can reuse package
evidence; package-input or artifact changes make it stale. Manual acceptance
evidence remains tied to the exact commit that was tested. It also verifies
the real packaged files/transfer, editor, and jobs
control dictionaries created by the main wx frame, an offline Unicode editor
round-trip, and transfer-queue rendering. It records Python/platform
information but never dumps environment or connection data.

Artifact integrity passes only for the release workflow's platform-specific
outputs: Windows `dist/hpc-client-gui/hpc-client-gui.exe`; Linux
`dist/hpc-client-gui/hpc-client-gui` or
`dist/releases/v{version}/hpc-client-gui-{version}-x86_64.AppImage`; and macOS
`dist/HPC Client GUI.app/Contents/MacOS/HPC Client GUI`. Python test stubs may
exercise the harness and retain their raw runtime sidecar, but their parent
report cannot pass artifact integrity. The candidate must also contain the
platform's x64 PE, ELF, or 64-bit Mach-O executable header; a script placed at
an extensionless Linux or macOS output path is not package evidence.

This is a real windowed wx run, not a headless test: the packaged terminal input
probe uses guarded Windows `SendInput` and requires the application window to be
foreground. A runner that cannot foreground the app must report the missing
terminal echo as a failure and must not send keys to another window; it must not
count a skipped or injected bridge callback as keyboard parity. Real-cluster authentication/MFA, X11,
clipboard/DnD, transfer conflict/resume, and production live output remain
manual release checks in `V2_MANUAL_GUI_TEST.md`.

Latest Windows attempt (2026-09-12, Python 3.12.4, dirty worktree based on HEAD
`12ce79935bf076e1062c57dc7dbd148bad2bfae1`, artifact SHA-256
`c83c1b05c157a97b040c705efe722855cd1511ee3b59de19c87341e18a38394f`): **FAIL**.
The process, wx runtime, frame, UI surfaces, editor round-trip, and PTY resize
passed; the xterm DOM focus query returned the helper textarea. This dirty-tree
run is not a dedicated clean-HEAD WebView2 readiness PASS. Foreground activation
was denied (`foreground_matches_frame=false`), so
the guarded probe sent no keys; DOM keydown/beforeinput/input, bridge input, and
SSH input counts were all zero. Terminal output/readback and downstream
round-trips consequently failed. The exact report is
`build/audit/wx-packaged-smoke-windows.json`.

A preceding build (`21141a8b3bb272269234bb18136afefe49927fa5530f85ca8aa5cec64c6c8394`)
did have the application foreground and accepted 36/36 `SendInput` events, but
still produced no terminal output. Together these attempts leave the native
keyboard → xterm → PTY boundary unresolved; neither run is a clean-HEAD release
artifact. Earlier packaged PASS evidence belongs to a different artifact and is
historical only. `GUI-TERM-001` remains **PARTIAL**.


## Isolated Linux CI display

The Linux release workflow requests HPC_GUI_TEST_XVFB_ISOLATED=1 only for the
packaged wx smoke. The request does not bypass the desktop-input guard. Before
each keyboard input phase, the smoke verifies GDK_BACKEND=x11, a local numeric
DISPLAY, a same-user Xvfb process bound to that display, Xvfb's -auth path,
a nonempty mode-0600 Xauthority file owned by the current user, the matching
same-user X11 socket and Xvfb PID, -nolisten tcp, no TCP listener on that
display's X11 port, and that the display does not match any active logind
session. If any proof is unavailable or inconsistent, input stops and the
smoke reports an unknown lock state.

A report with desktop_lock_state=isolated_test_display proves only that the
keyboard input remained inside the verified virtual display. It does not prove
that a real desktop is unlocked and does not replace manual X11, clipboard,
keyboard, or user-acceptance checks.
