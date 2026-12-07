"""Small wx view helpers for native ownership and list column captions."""


def bind_owner_destroy(wx, host, cleanup):
    """Ignore child destroy events and accept native top-level wrapper changes."""
    owner_id = host.GetId()

    def on_destroy(event):
        try:
            if event.GetId() == owner_id:
                cleanup()
        finally:
            event.Skip()

    host.Bind(wx.EVT_WINDOW_DESTROY, on_destroy)


def set_column_label(listing, index, label):
    """wx.ListCtrl.SetColumn expects a ListItem, not a string."""
    column = listing.GetColumn(index)
    column.SetText(label)
    listing.SetColumn(index, column)


def list_item_index_at_client_point(listing, point):
    """Resolve a client point against nearby native rows and fall back safely."""
    count = listing.GetItemCount()
    hit_index = -1
    shifted_point = point
    first_rect_y = 0
    if count:
        try:
            first_rect_y = listing.GetItemRect(0).GetY()
            if first_rect_y:
                shifted_point = type(point)(point.x, point.y + first_rect_y)
        except (AttributeError, RuntimeError, TypeError):
            pass
    try:
        hit_index, _flags = listing.HitTest(point)
    except (AttributeError, RuntimeError):
        pass

    indexes = (
        tuple(index for index in (hit_index, hit_index - 1, hit_index + 1) if 0 <= index < count)
        if 0 <= hit_index < count
        else range(count)
    )

    def row_for(candidate):
        checked = False
        for index in indexes:
            try:
                rect = listing.GetItemRect(index)
                checked = True
                if rect.Contains(candidate):
                    return index, checked
            except (AttributeError, RuntimeError):
                continue
        return None, checked

    raw_row, raw_checked = row_for(point)
    shifted_row, shifted_checked = (None, False)
    if shifted_point is not point:
        shifted_row, shifted_checked = row_for(shifted_point)

    # Native GTK hit testing uses the list body origin while GetItemRect can
    # include the report header. Prefer the adjusted rectangle when it agrees
    # with HitTest; retain raw geometry when it agrees with the native result.
    if 0 <= hit_index < count:
        if raw_row == hit_index:
            return raw_row
        if shifted_row == hit_index:
            return shifted_row
        if raw_row is not None:
            return raw_row
        if shifted_row is not None:
            return shifted_row
        return hit_index if not (raw_checked or shifted_checked) else -1

    if raw_row is not None:
        return raw_row
    return shifted_row if shifted_row is not None else -1


def call_after_if_alive(wx, owner, callback, *args, alive=None):
    """Post a UI callback only while its wx owner and app are still alive.

    The queued wrapper checks again on the UI thread because the owner can be
    destroyed after a worker posts the callback but before wx dispatches it.
    The pre-post guard is Python-only: wx object probes are unsafe from worker
    threads while a window is being torn down.
    """
    def state_is_alive():
        try:
            return alive is None or bool(alive())
        except Exception:
            return False

    def owner_is_alive_on_ui_thread():
        try:
            return wx.GetApp() is not None and (
                owner is None or not owner.IsBeingDeleted()
            )
        except Exception:
            return False

    if not state_is_alive():
        return False

    def invoke():
        if state_is_alive() and owner_is_alive_on_ui_thread():
            callback(*args)

    try:
        wx.CallAfter(invoke)
    except RuntimeError:
        return False
    return True


def mnemonic_safe(text) -> str:
    """Escape "&" so wx shows it instead of reading it as a mnemonic marker."""
    return str(text).replace("&", "&&")


def notebook_page_label(text) -> str:
    """Notebook tabs treat "&" as a mnemonic only on Windows."""
    import sys

    return mnemonic_safe(text) if sys.platform == "win32" else str(text)


def refit_dialog_when_shown(wx, dialog):
    """Centre a fitted dialog now and refit it once its modal loop is running.

    GTK can report undersized native buttons until a dialog is realized, so a
    Fit() made at construction may leave the buttons clipped and unusable.
    """
    def refit():
        try:
            if dialog and not dialog.IsBeingDeleted():
                dialog.Layout()
                dialog.Fit()
                dialog.CentreOnParent()
        except RuntimeError:
            pass

    try:
        dialog.CentreOnParent()
    except RuntimeError:
        pass
    call_after_if_alive(wx, None, refit)


def recentre_dialog_when_shown(wx, dialog):
    """Centre a fixed-size dialog now and again once its modal loop runs."""
    def recentre():
        try:
            if dialog and not dialog.IsBeingDeleted():
                dialog.CentreOnParent()
        except RuntimeError:
            pass

    try:
        dialog.CentreOnParent()
    except RuntimeError:
        pass
    call_after_if_alive(wx, None, recentre)
