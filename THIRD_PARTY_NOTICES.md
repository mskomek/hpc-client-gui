# Third-Party Notices

HPC Client GUI itself is licensed under the PolyForm Noncommercial License
1.0.0. Commercial use remains governed by the separate `COMMERCIAL_LICENSE.md`.
This application also bundles third-party runtime dependencies, each of which
remains distributed under its own license. No third-party component is
relicensed under the HPC Client GUI license.

## Bundled runtime dependencies

The V2 production runtime is wx (wxPython). Qt/PySide6 entries below apply
only to the preserved `legacy_qt/` compatibility sources and are not shipped
in V2 production packages.

| Component | License | Notes |
| --- | --- | --- |
| wxPython | wxWindows Library Licence | V2 production GUI runtime |
| PySide6 (legacy-only) | LGPLv3 terms used by this project | Qt for Python bindings (legacy, not shipped in V2 production package) |
| shiboken6 (legacy-only) | LGPLv3 terms used by this project | CPython bindings generator for Qt (legacy runtime support for PySide6) |
| Qt libraries (legacy-only) | Applicable Qt LGPL terms | Qt libraries distributed through PySide6 (legacy, not shipped in V2 production package) |
| xterm.js / @xterm/addon-fit | MIT | Vendored embedded-terminal assets; license and provenance are in `src/hpc_gui/assets/terminal/NOTICE.md` |
| paramiko | LGPL-2.1+ | SSHv2 protocol implementation |
| cryptography | Apache-2.0 / BSD | Cryptographic primitives used by paramiko |

`cryptography`'s license texts (Apache-2.0, with additional terms under the
BSD 3-Clause License) ship inside the packaged application's `_internal`
directory as part of its wheel distribution metadata.

Paramiko (LGPL-2.1+) does not ship its full license text in its PyPI wheel
metadata, so its canonical text is bundled directly in
`third_party_licenses/`. The Qt license text remains in the repository for
legacy compatibility work; it is not a shipped V2 runtime component.

- `third_party_licenses/paramiko-LGPL-2.1.txt` — GNU Lesser General Public
  License v2.1, covering paramiko (unmodified, taken from paramiko's own
  wheel distribution).
- `src/hpc_gui/assets/terminal/NOTICE.md` — bundled xterm.js and addon-fit
  provenance plus the complete MIT license text. This file ships with the
  terminal assets in Windows and Linux packages.

LGPL-covered components may be replaced or modified under the rights granted
by the LGPL. The exact dependency versions shipped in each
binary release are recorded in the generated `THIRD_PARTY_VERSIONS.txt`
manifest, and the machine-readable dependency inventory is in
`SBOM.cdx.json`. `QT_LGPL_SOURCE_OFFER.md` documents older releases that
contained Qt and is not included in current V2 packages.

## License texts

The `LICENSE`, `COMMERCIAL_LICENSE.md`, this notices file,
`THIRD_PARTY_VERSIONS.txt`, and `SBOM.cdx.json`, and
`third_party_licenses/` all ship alongside the packaged application. If you
receive a copy of this software without them, obtain the missing notices from
the corresponding source or release materials before redistributing it.
