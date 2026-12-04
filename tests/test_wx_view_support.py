from hpc_gui.wx_view_support import list_item_index_at_client_point


class _Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y


class _Rect:
    def __init__(self, top, bottom):
        self.top = top
        self.bottom = bottom

    def Contains(self, point):
        return self.top <= point.y < self.bottom


class _Listing:
    def GetItemCount(self):
        return 3

    def GetItemRect(self, index):
        return _Rect(index * 20, (index + 1) * 20)

    def HitTest(self, point):
        # Some native GTK builds report the row after the point's rectangle.
        return (min(point.y // 20 + 1, 2), 0)


def test_row_rectangle_wins_when_native_hit_test_is_offset():
    assert list_item_index_at_client_point(_Listing(), _Point(5, 25)) == 1


def test_native_hit_test_remains_fallback_outside_row_rectangles():
    listing = _Listing()
    listing.GetItemRect = lambda _index: _Rect(0, 1)
    listing.HitTest = lambda _point: (2, 0)

    assert list_item_index_at_client_point(listing, _Point(5, 25)) == 2


def test_native_hit_test_fallback_when_row_geometry_raises():
    listing = _Listing()

    def broken_rect(_index):
        raise RuntimeError("control is closing")

    listing.GetItemRect = broken_rect
    listing.HitTest = lambda _point: (1, 0)

    assert list_item_index_at_client_point(listing, _Point(5, 25)) == 1
