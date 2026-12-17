"""Assemble VcXsrv component notices from the upstream source checkout.

Usage: python -I scripts/build_vcxsrv_notices.py <vcxsrv repo checkout> third_party_licenses/vcxsrv-components-NOTICES.txt

Rebuild it when the pinned VcXsrv version in scripts/vcxsrv_pin.py changes.
"""
import re
import sys
from pathlib import Path

COMMIT = "b1c7712a2584b263f44fa24e8c493f4f59c472ea"
SECTIONS = [
    ("X.Org X server (vcxsrv.exe)", "xorg-server/COPYING"),
    ("X.Org server fonts", "xorg-server/fonts.src/COPYING"),
    ("xkeyboard-config (xkbdata)", "xorg-server/xkeyboard-config/COPYING"),
    ("Mesa (swrast_dri.dll, swrastwgl_dri.dll, GLX)", "mesalib/docs/license.rst"),
    ("libtxc_dxtn (dxtn.dll)", "dxtn/txc_compress_dxtn.c"),
    ("FreeType (freetype.dll) - licence choice", "freetype/LICENSE.TXT"),
    ("FreeType (freetype.dll) - FreeType License (FTL)", "freetype/docs/FTL.TXT"),
    ("OpenSSL (libcrypto-3-x64.dll)", "openssl/LICENSE.txt"),
    ("zlib (zlib1.dll)", "zlib/LICENSE"),
    ("pixman", "pixman/COPYING"),
    ("libX11 (libX11.dll)", "libX11/COPYING"),
    ("libxcb (libxcb.dll)", "libxcb/COPYING"),
    ("libXau (libXau.dll)", "libXau/COPYING"),
    ("libXdmcp", "libXdmcp/COPYING"),
    ("libXext (libXext.dll)", "libXext/COPYING"),
    ("libXmu (libXmu.dll)", "libXmu/COPYING"),
    ("libXfont2", "libXfont2/COPYING"),
    ("libfontenc", "libfontenc/COPYING"),
    ("libxkbfile", "libxkbfile/COPYING"),
    ("xtrans", "X11/xtrans/COPYING"),
    ("xkbcomp (xkbcomp.exe)", "xkbcomp/COPYING"),
    ("xauth (xauth.exe)", "apps/xauth/COPYING"),
    ("xhost (xhost.exe)", "apps/xhost/COPYING"),
    ("xrdb (xrdb.exe)", "apps/xrdb/COPYING"),
    ("xwininfo (xwininfo.exe)", "apps/xwininfo/COPYING"),
    ("PThreads4W", "pthreads/NOTICE"),
    ("PThreads4W - Apache License 2.0", "pthreads/LICENSE"),
    ("Expat", "expat/COPYING"),
    ("Fontconfig", "fontconfig/COPYING"),
]

HEADER = f"""VcXsrv bundled component notices
================================

The Windows package of HPC Client GUI ships unmodified binaries from the
VcXsrv 21.1.16.1 release (a subset: the installer, uninstaller and unused
tools are removed). VcXsrv as a whole is distributed under the GNU General
Public License v3 (see vcxsrv-GPL-3.0.txt). It contains the components
below, each under its own licence. The texts are copied verbatim from the
upstream source:

  https://github.com/marchaesen/vcxsrv  tag 21.1.16.1  commit {COMMIT}

The Microsoft Visual C++ runtime DLLs (vcruntime140.dll, vcruntime140_1.dll,
msvcp140.dll) are redistributed as part of VcXsrv under Microsoft's
Visual C++ Redistributable terms.

"""


def leading_comment(text: str) -> str:
    m = re.match(r"\s*/\*(.*?)\*/", text, re.S)
    if not m:
        raise SystemExit("no leading licence comment")
    lines = [re.sub(r"^\s*\* ?", "", ln) for ln in m.group(1).splitlines()]
    return "\n".join(lines).strip() + "\n"


def main() -> int:
    repo, out = Path(sys.argv[1]), Path(sys.argv[2])
    parts = [HEADER]
    for title, rel in SECTIONS:
        raw = (repo / rel).read_text(encoding="utf-8", errors="strict")
        body = leading_comment(raw) if rel.endswith((".c", ".cc")) else raw
        body = body.replace("\r\n", "\n").rstrip() + "\n"
        bar = "=" * 78
        parts.append(f"{bar}\n{title}\nSource file: {rel}\n{bar}\n\n{body}\n")
    out.write_text("".join(parts), encoding="utf-8", newline="\n")
    print(f"wrote {out} ({out.stat().st_size} bytes, {len(SECTIONS)} sections)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
