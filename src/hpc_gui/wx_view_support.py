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
    try:
        hit_index, _flags = listing.HitTest(point)
    except (AttributeError, RuntimeError):
        pass

    if 0 <= hit_index < count:
        for index in (hit_index, hit_index - 1, hit_index + 1):
            if not 0 <= index < count:
                continue
            try:
                if listing.GetItemRect(index).Contains(point):
                    return index
            except RuntimeError:
                continue
        return hit_index

    for index in range(count):
        try:
            if listing.GetItemRect(index).Contains(point):
                return index
        except RuntimeError:
            return -1
    return -1


def call_after_if_alive(wx, owner, callback, *args, alive=None):
    """Post a UI callback only while its wx owner and app are still alive.

    The queued wrapper checks again on the UI thread because the owner can be
    destroyed after a worker posts the callback but before wx dispatches it.
    """
    def can_run():
        try:
            if alive is not None and not alive():
                return False
            if wx.GetApp() is None:
                return False
            return owner is None or not owner.IsBeingDeleted()
        except Exception:
            return False

    if not can_run():
        return False

    def invoke():
        if can_run():
            callback(*args)

    try:
        wx.CallAfter(invoke)
    except RuntimeError:
        return False
    return True
