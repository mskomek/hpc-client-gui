from threading import Thread, current_thread

from hpc_gui.wx_view_support import (
    call_after_if_alive,
    list_item_index_at_client_point,
)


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

    def GetY(self):
        return self.top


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


def test_header_adjusted_row_agrees_with_native_hit_over_raw_header_rect():
    class _HeaderOffsetListing(_Listing):
        def GetItemRect(self, index):
            return _Rect(26 + index * 25, 51 + index * 25)

        def HitTest(self, point):
            return (min(point.y // 25, 2), 0)

    assert list_item_index_at_client_point(_HeaderOffsetListing(), _Point(5, 37)) == 1


def test_header_adjusted_point_finds_row_when_raw_point_misses():
    class _HeaderOffsetListing(_Listing):
        def GetItemRect(self, index):
            return _Rect(26 + index * 25, 51 + index * 25)

        def HitTest(self, point):
            return (min(point.y // 25, 2), 0)

    assert list_item_index_at_client_point(_HeaderOffsetListing(), _Point(5, 1)) == 0


def test_raw_client_row_wins_when_native_hit_matches_with_header_origin():
    class _HeaderOffsetListing(_Listing):
        def GetItemRect(self, index):
            return _Rect(26 + index * 25, 51 + index * 25)

        def HitTest(self, _point):
            return (1, 0)

    assert list_item_index_at_client_point(_HeaderOffsetListing(), _Point(5, 62)) == 1


def test_valid_native_hit_is_rejected_outside_row_rectangles():
    listing = _Listing()
    listing.GetItemRect = lambda _index: _Rect(0, 1)
    listing.HitTest = lambda _point: (2, 0)

    assert list_item_index_at_client_point(listing, _Point(5, 25)) == -1


def test_native_hit_test_fallback_when_row_geometry_raises():
    listing = _Listing()

    def broken_rect(_index):
        raise RuntimeError("control is closing")

    listing.GetItemRect = broken_rect
    listing.HitTest = lambda _point: (1, 0)

    assert list_item_index_at_client_point(listing, _Point(5, 25)) == 1


def test_worker_post_defers_wx_liveness_probes_until_ui_callback():
    ui_thread = current_thread()
    pending = []
    calls = []

    class _Wx:
        def GetApp(self):
            assert current_thread() is ui_thread
            return object()

        def CallAfter(self, callback):
            pending.append(callback)

    class _Owner:
        def IsBeingDeleted(self):
            assert current_thread() is ui_thread
            return False

    posted = []
    worker = Thread(
        target=lambda: posted.append(
            call_after_if_alive(_Wx(), _Owner(), calls.append, "ran")
        )
    )
    worker.start()
    worker.join(timeout=2)

    assert not worker.is_alive()
    assert posted == [True]
    assert len(pending) == 1
    pending.pop()()
    assert calls == ["ran"]
