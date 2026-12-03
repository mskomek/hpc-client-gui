"""Helpers for assertions over local and remote wx listings."""


def content_rows(listing):
    """Visible entries excluding the navigation-only parent row."""
    return [
        (index, listing.GetItemText(index))
        for index in range(listing.GetItemCount())
        if listing.GetItemText(index) != ".."
    ]


def content_row(listing, name):
    return next(index for index, label in content_rows(listing) if label == name)


def select_content_row(listing, name):
    index = content_row(listing, name)
    listing.Select(index)
    return index


def row_context_screen_point(listing, index, wx_module):
    """Return a screen point inside the requested row's native rectangle."""
    rect = listing.GetItemRect(index)
    y = rect.y + max(1, rect.height // 2)
    width = max(1, rect.width)
    for fraction in (0.5, 0.25, 0.75, 0.9, 0.1):
        x = rect.x + min(width - 1, int(width * fraction))
        client_point = wx_module.Point(x, y)
        if listing.GetItemRect(index).Contains(client_point):
            return listing.ClientToScreen(client_point)
    raise AssertionError(
        f"list geometry did not yield a hit point for row {index}: {rect!r}"
    )
