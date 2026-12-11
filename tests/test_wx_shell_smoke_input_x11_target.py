"""X11 input must land inside the verified foreground application window."""

from hpc_gui.wx_shell_smoke_input_x11 import (
    pointer_hit_path_contains_active_window,
)


def test_window_manager_frame_is_allowed_only_when_app_frame_is_on_hit_path():
    assert pointer_hit_path_contains_active_window(
        "0x2001c4",
        "0x4000a1",
        [0x2001C4, 0x4000A1, 0x4000A2],
    )


def test_window_manager_decoration_hit_is_rejected():
    assert not pointer_hit_path_contains_active_window(
        "0x2001c4",
        "0x4000a1",
        ["0x2001c4", "0x2001ca"],
    )


def test_pointer_path_must_start_at_observed_window():
    assert not pointer_hit_path_contains_active_window(
        "0x2001c4",
        "0x4000a1",
        ["0x200255", "0x4001da"],
    )


def test_unavailable_or_malformed_pointer_path_fails_closed():
    assert not pointer_hit_path_contains_active_window(
        "0x2001c4", "0x4000a1", None
    )
    assert not pointer_hit_path_contains_active_window(
        "not-a-window", "0x4000a1", ["0x2001c4", "0x4000a1"]
    )
