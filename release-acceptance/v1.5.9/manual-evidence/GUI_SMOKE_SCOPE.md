# V2 package GUI smoke evidence scope

This file explains the local W01–W10 and L01–L10 labels in the assistant-observed
VM smoke reports. They are capture labels only. The repository contains no
formal M01–M10 definitions in this candidate, so these observations do not claim
to satisfy the human manual acceptance plan in the final release gate.

| Local label | Windows / Linux observation |
|---|---|
| 01 | App launch and visible version |
| 02 | Main connection screen / navigation |
| 03 | Windows blank connection form cancelled; Linux basic connection screen inspected |
| 04 | Disconnected terminal screen |
| 05 | Jobs screen, without job actions |
| 06 | Directories and/or files screen, without remote operations |
| 07 | Harmless editor text, lint and discard |
| 08 | Plugin manager inspected without install/update |
| 09 | Settings and startup logs inspected read-only |
| 10 | Turkish/English screens and clean close prompt |

Windows-specific screenshots and UI Automation snapshots are under `windows/`.
Linux AppImage screenshots and the candidate release manifest are under `linux/`.
The JSON observation files contain the exact package identity, timestamps,
limitations, and SHA-256 references.

Neither VM smoke record establishes live TRUBA behavior, a production job or
transfer workflow, or human manual acceptance. TRUBA remains a separate
user-reported attestation. The user's unsigned-macOS decision is represented by
the separate hash-bound waiver file; no macOS GUI record is included.
