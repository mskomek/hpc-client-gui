"""The Jobs "Updated" label shows local clock time, not a raw ISO stamp (F8)."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from hpc_gui.jobs.jobs_refresh_controller import display_refresh_time


def test_iso_utc_stamp_is_shown_as_local_clock_time():
    stamp = datetime(2026, 12, 7, 11, 38, 1, 573281, tzinfo=timezone.utc)

    shown = display_refresh_time(stamp.isoformat())

    assert re.fullmatch(r"\d\d:\d\d:\d\d", shown)
    assert shown == stamp.astimezone().strftime("%H:%M:%S")
    assert "+00:00" not in shown and "T" not in shown


def test_unparseable_stamp_is_passed_through():
    assert display_refresh_time("not-a-time") == "not-a-time"
    assert display_refresh_time("") == ""
