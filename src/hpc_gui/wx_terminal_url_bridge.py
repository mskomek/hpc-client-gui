"""Restricted, local-only WebKitGTK terminal command envelope.

wxGTK WebKit blocks wxWebView.RunScript under the terminal page's strict
CSP. Use same-document *file* fragment navigation to deliver commands to
the already-loaded, vendored bridge; JavaScript messages carry results back.

No JavaScript evaluation, remote URLs, or persistent command files.
Callers must not record generated fragment URLs (they contain terminal text).
"""
from __future__ import annotations

import json
import re
import sys
from urllib.parse import quote


def uses_fragment_transport(platform: str | None = None) -> bool:
    """True where wx wraps RunScript*/RunScriptAsync code in eval().

    wxWidgets 3.2 sends every script through wxJSScriptWrapper, which calls
    eval(). WebKit (wxGTK and wxOSX/WKWebView) applies the page CSP to that
    eval, so script-src 'self' silently drops every Python-to-JS call there.
    WebView2 ExecuteScript is exempt, so Windows keeps RunScriptAsync.
    """
    platform = sys.platform if platform is None else platform
    return platform.startswith("linux") or platform == "darwin"

_ALLOWED = frozenset({
    "hpcWrite", "hpcClear", "hpcPaste", "hpcPasteOwned", "hpcFocus", "hpcSetFontSize",
    "hpcFit", "hpcFind", "hpcFindNext", "hpcFindPrev",
    "hpcGetScreenState", "hpcSetAccessibilityLabel", "hpcRequestDiagnostics",
    "hpcSetSessionGeneration",
})
_CALL = re.compile(r"^\s*window\.(hpc\w+)\s*&&\s*window\.\1\((.*)\)\s*;?\s*$", re.S)


def _valid_accessibility_label(value: object) -> bool:
    """Match JavaScript's UTF-16 string.length limit of 256 code units."""
    if not isinstance(value, str):
        return False
    try:
        # Python len() counts Unicode code points; JavaScript string.length
        # counts UTF-16 units (emoji typically use two). Reject ill-formed
        # surrogate text rather than forwarding an unrepresentable label.
        return len(value.encode("utf-16-le")) <= 512
    except UnicodeEncodeError:
        return False


def parse_terminal_call(code: str) -> tuple[str, object] | None:
    """Accept only fixed bridge method calls with JSON data arguments."""
    match = _CALL.fullmatch(code)
    if match is None or match.group(1) not in _ALLOWED:
        return None
    method, value = match.groups()
    try:
        arg = json.loads(value) if value.strip() else None
    except (TypeError, ValueError):
        return None
    if method in {"hpcWrite", "hpcPaste", "hpcFind"} and not isinstance(arg, str):
        return None
    if method == "hpcPasteOwned" and (
        not isinstance(arg, dict) or set(arg) != {"text", "generation"}
        or not isinstance(arg["text"], str) or type(arg["generation"]) is not int
        or not 0 <= arg["generation"] <= 9007199254740991
    ):
        return None
    if method == "hpcSetAccessibilityLabel" and not _valid_accessibility_label(arg):
        return None
    if method == "hpcRequestDiagnostics" and (type(arg) is not int or not 1 <= arg <= 9007199254740991):
        return None
    if method == "hpcSetSessionGeneration" and (type(arg) is not int or not 0 <= arg <= 9007199254740991):
        return None
    if method == "hpcSetFontSize" and (type(arg) is not int or not 6 <= arg <= 32):
        return None
    if method in {
        "hpcClear", "hpcFocus", "hpcFit", "hpcFindNext",
        "hpcFindPrev", "hpcGetScreenState",
    } and arg is not None:
        return None
    return method, arg


def encode_terminal_fragment(
    seq: int,
    method: str,
    arg: object = None,
    *,
    channel: str | None = None,
    session_generation: int | None = None,
    attempt: int | None = None,
) -> str:
    """Encode a whitelisted action in a fragment, never query/path/network."""
    if type(seq) is not int or seq < 1 or method not in _ALLOWED:
        raise ValueError("invalid terminal bridge command")
    if method == "hpcSetAccessibilityLabel" and not _valid_accessibility_label(arg):
        raise ValueError("invalid accessibility label")
    payload = {"seq": seq, "op": method, "arg": arg}
    if session_generation is not None:
        if type(session_generation) is not int or not 0 <= session_generation <= 9007199254740991:
            raise ValueError("invalid terminal session generation")
        payload["generation"] = session_generation
    if attempt is not None:
        # A distinct value per native load keeps every resend a same-document
        # fragment navigation: WebKit reloads the page for the identical URL.
        if type(attempt) is not int or not 0 <= attempt <= 9007199254740991:
            raise ValueError("invalid terminal bridge attempt")
        payload["attempt"] = attempt
    if channel is not None:
        if not re.fullmatch(r"[0-9a-f]{32}", channel):
            raise ValueError("invalid terminal bridge channel")
        payload["channel"] = channel
    envelope = json.dumps(payload, ensure_ascii=True, separators=(",", ":"))
    return "#hpc=" + quote(envelope, safe="")


__all__ = ["parse_terminal_call", "encode_terminal_fragment"]
