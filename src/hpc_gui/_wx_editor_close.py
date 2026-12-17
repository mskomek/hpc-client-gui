"""User initiated document close flow for the wx editor."""

from __future__ import annotations


def user_close_tab(ctx, save_document, index=None) -> bool:
    try:
        import wx
    except ImportError as exc:
        raise RuntimeError("wxPython is not installed") from exc

    model = ctx["model"]
    state = ctx["state"]
    tabs = ctx["doc_tabs"]
    if state.get("closed") or state.get("in_flight"):
        return False
    docs = model.controller.documents
    idx = model.controller.active_index if index is None else int(index)
    if not 0 <= idx < len(docs):
        return False
    doc = docs[idx]

    def close_document(target) -> bool:
        try:
            current_idx = next(i for i, current in enumerate(model.controller.documents) if current is target)
        except StopIteration:
            return False
        closed = ctx["close_tab_leaf"](current_idx, force=True)
        if closed and not model.controller.documents:
            model.open("", "", is_local=False)
            ctx["editor"].ChangeValue("")
            ctx["remote_path"].ChangeValue("")
            model.controller.active_index = 0
            ctx["refresh_tabs"]()
            ctx["update_dirty_marker"]()
        return closed

    if doc.dirty:
        choice = wx.MessageBox(
            ctx["close_prompt"], ctx["title"],
            wx.YES_NO | wx.CANCEL | wx.ICON_WARNING, ctx["host"],
        )
        if choice == wx.CANCEL:
            return False
        if choice == wx.NO:
            return close_document(doc)
        if choice != wx.YES:
            return False
        model.controller.active_index = idx
        tabs.SetSelection(idx)
        ctx["editor"].ChangeValue(doc.content)
        ctx["remote_path"].ChangeValue(doc.path)
        identity_key = doc.canonical_key

        def close_after_save():
            # Saving replaces the immutable model instance. Rebind to that saved
            # instance only if it still represents the requested document.
            target = next((current for current in model.controller.documents
                           if current is model.controller.active
                           and current.canonical_key == identity_key), None)
            if target is not None:
                close_document(target)

        save_document(on_done=close_after_save)
        return True
    return close_document(doc)
