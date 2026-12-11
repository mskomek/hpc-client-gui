"""Detached windows never open larger than a 1366x768 work area (F21)."""

from __future__ import annotations

from types import SimpleNamespace

from hpc_gui.wx_host import fit_frame_to_display


class _Size(SimpleNamespace):
    pass


class _Area:
    def __init__(self, width, height):
        self.x = self.y = 0
        self.width, self.height = width, height
        self.right, self.bottom = width - 1, height - 1

    def Contains(self, point):
        return 0 <= point.x <= self.right and 0 <= point.y <= self.bottom


class _Frame:
    def __init__(self, size, minimum, position=(0, 0)):
        self.size = _Size(width=size[0], height=size[1])
        self.minimum = _Size(width=minimum[0], height=minimum[1])
        self.position = _Size(x=position[0], y=position[1])
        self.centred = False

    def GetSize(self):
        return self.size

    def SetSize(self, size):
        self.size = size

    def GetMinSize(self):
        return self.minimum

    def SetMinSize(self, size):
        self.minimum = size

    def GetPosition(self):
        return self.position

    def CentreOnScreen(self):
        self.centred = True


def _wx(area):
    class Display:
        @staticmethod
        def GetFromWindow(_window):
            return 0

        def __init__(self, _index):
            pass

        def GetClientArea(self):
            return area

    return SimpleNamespace(Display=Display, Size=lambda w, h: _Size(width=w, height=h))


def test_oversized_window_is_clamped_and_recentred():
    frame = _Frame((1500, 900), (1400, 800), position=(100, 50))

    fit_frame_to_display(_wx(_Area(1366, 728)), frame)

    assert (frame.size.width, frame.size.height) == (1366, 728)
    assert (frame.minimum.width, frame.minimum.height) == (1366, 728)
    assert frame.centred


def test_window_that_fits_is_left_alone():
    frame = _Frame((900, 650), (400, 300), position=(100, 50))

    fit_frame_to_display(_wx(_Area(1366, 728)), frame)

    assert (frame.size.width, frame.size.height) == (900, 650)
    assert not frame.centred
