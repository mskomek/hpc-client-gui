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
| VcXsrv | GPL-3.0-or-later | Windows package only; unmodified upstream binaries (a subset: the installer, uninstaller and unused tools are removed) run as a separate program (not linked) |
| PuTTY plink | MIT | Windows GUI package only; standalone upstream executable, run as a separate program |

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

## VcXsrv (Windows package only)

The Windows package bundles unmodified upstream binaries (a subset: the installer, uninstaller and unused tools are removed), fetched at build
time from the official upstream release:

- Version: `21.1.16.1` (tag `21.1.16.1`)
- Installer URL: `https://github.com/marchaesen/vcxsrv/releases/download/21.1.16.1/vcxsrv-64.21.1.16.1.installer.exe`
- Installer SHA-256: `DF7FED8F49665D0592528AB6BE9D07111EA73C6848283D128B77690E05B8F90B`
- Upstream source: `https://github.com/marchaesen/vcxsrv` (also mirrored at
  `https://sourceforge.net/projects/vcxsrv/`)

The bundled VcXsrv binaries run as a separate program started by the
application; they are not linked into it. VcXsrv itself bundles further
components under their own licences (including X.Org/MIT-licensed code,
Mesa, FreeType, OpenSSL `libcrypto`, and the Microsoft VC++ runtime); the
verbatim notices of the bundled components are in
`third_party_licenses/vcxsrv-components-NOTICES.txt`.

The `libiconv-2.dll` (LGPL), `libxml2-2.dll`, `libgcc_s_sjlj-1.dll` and
`libwinpthread-1.dll` DLLs are only needed by the removed `xclock.exe` and
`xlaunch.exe` helpers and are not shipped.

Written source offer: the corresponding VcXsrv source is available from the
upstream links above, and on request from the project for three years from
the date you received this package.

- `third_party_licenses/vcxsrv-GPL-3.0.txt` — GNU General Public License v3,
  covering VcXsrv (GPL-3.0-or-later; unmodified upstream binaries (a subset:
  the installer, uninstaller and unused tools are removed)).
- `third_party_licenses/vcxsrv-components-NOTICES.txt` — verbatim notices of
  the components VcXsrv bundles, copied from upstream tag `21.1.16.1`
  (commit `b1c7712a2584b263f44fa24e8c493f4f59c472ea`).

## PuTTY plink (Windows GUI package only)

The package includes the standalone PuTTY `plink.exe` from upstream release
0.85, verified against the official `sha256sums` manifest:

- URL: `https://the.earth.li/~sgtatham/putty/0.85/w64/plink.exe`
- SHA-256: `969f36879d5716aa1a9811f43a6a6510e8f08372dbeb9695b810b9c776f39c75`
- License: MIT; full upstream text is in `third_party_licenses/putty-MIT.txt`.
- `plink.exe` is launched as a separate process and is not linked into HPC Client GUI.

## License texts

The `LICENSE`, `COMMERCIAL_LICENSE.md`, this notices file,
`THIRD_PARTY_VERSIONS.txt`, and `SBOM.cdx.json`, and
`third_party_licenses/` all ship alongside the packaged application. If you
receive a copy of this software without them, obtain the missing notices from
the corresponding source or release materials before redistributing it.
