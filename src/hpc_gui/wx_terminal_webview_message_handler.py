"""Register the structured message endpoint used by terminal WebViews."""


def register_terminal_message_handler(webview) -> tuple[str, bool]:
    """Register the first supported handler name and report the outcome."""
    for name in ("hpc", "wx_msg"):
        try:
            webview.AddScriptMessageHandler(name)
        except Exception:
            continue
        return name, True
    return "wx_msg", False
