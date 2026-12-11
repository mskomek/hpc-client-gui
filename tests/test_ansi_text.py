from hpc_gui.services.ansi_text import ansi_segments, strip_ansi


def test_ansi_segments_apply_combined_sgr_and_reset():
    segments = ansi_segments("plain\x1b[103;30;1mhead\x1b[0mtail")
    assert [text for text, _style in segments] == ["plain", "head", "tail"]
    assert segments[0][1] == {"fg": None, "bg": None, "bold": False}
    assert segments[1][1] == {"fg": "#000000", "bg": "#ffff55", "bold": True}
    assert segments[2][1] == {"fg": None, "bg": None, "bold": False}


def test_strip_ansi_removes_sgr_and_other_csi_controls():
    assert strip_ansi("A\x1b[31mB\x1b[0m\x1b[2KC\x1b]0;title\x07") == "ABC"
