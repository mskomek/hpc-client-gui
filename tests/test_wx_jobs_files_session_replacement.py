"""Jobs Files session replacement must reject late listings from old sessions."""

from threading import Event, Lock

import pytest

wx = pytest.importorskip("wx")

from mock_hpc_files import MockRemoteFilesBackend
from support.wx_jobs_test_harness import (
    build_workspace,
    close_frame,
    pump_wx,
    select_job,
)


def _listing_names(browser):
    listing = browser._wx_remote_controls["listing"]
    return [listing.GetItemText(index) for index in range(listing.GetItemCount())]


@pytest.mark.gui
@pytest.mark.wx
@pytest.mark.concurrency
def test_session_replacement_ignores_late_files_listing(monkeypatch):
    old_listing_started = Event()
    release_old_listing = Event()
    old_completion_processed = Event()
    old_listing_lock = Lock()
    old_listing_counts = {"started": 0, "returned": 0}

    class DelayedBackend(MockRemoteFilesBackend):
        def iterdir_entries(self, path):
            if path == "/work/old":
                with old_listing_lock:
                    old_listing_counts["started"] += 1
                old_listing_started.set()
                if not release_old_listing.wait(5):
                    raise TimeoutError("old session listing was not released")
                entries = super().iterdir_entries(path)
                with old_listing_lock:
                    old_listing_counts["returned"] += 1
                return entries
            return super().iterdir_entries(path)

    old_backend = DelayedBackend()
    old_backend.entries.update({"/work/old": True, "/work/old/old.txt": False})
    new_backend = MockRemoteFilesBackend()
    new_backend.entries.update({"/work/new": True, "/work/new/new.txt": False})
    jobs = [{
        "id": "old-job", "state": "RUNNING", "name": "old",
        "workdir": "/work/old",
    }]
    session_state = {
        "session": {
            "id": "old-session",
            "files": old_backend,
            "profile": {"cluster_id": "old-cluster", "profile_id": "old-profile"},
        }
    }
    new_session = {
        "id": "new-session",
        "files": new_backend,
        "profile": {"cluster_id": "new-cluster", "profile_id": "new-profile"},
    }
    _app, frame, panel = build_workspace(
        list_jobs=lambda: jobs,
        session_state=session_state,
    )
    try:
        controls = panel._wx_jobs_controls
        panel._wx_jobs_refresh_jobs()
        assert pump_wx(
            lambda: controls["jobs"].GetItemCount() == 1
            and controls["jobs"].GetItemText(0) == "old-job"
        )

        controls["notebook"].SetSelection(4)
        select_job(panel)
        assert pump_wx(old_listing_started.is_set)
        with old_listing_lock:
            expected_old_listings = old_listing_counts["started"]
        assert expected_old_listings == 1

        original_call_after = wx.CallAfter

        def call_after_with_old_result_handshake(callback, *args):
            entries = args[0] if args else ()
            is_old_result = (
                getattr(callback, "__name__", "") == "done"
                and any(
                    getattr(entry, "path", "") == "/work/old/old.txt"
                    for entry in entries
                )
            )
            if not is_old_result:
                return original_call_after(callback, *args)

            def process_and_signal():
                try:
                    callback(*args)
                finally:
                    old_completion_processed.set()

            return original_call_after(process_and_signal)

        monkeypatch.setattr(wx, "CallAfter", call_after_with_old_result_handshake)

        jobs[:] = [{
            "id": "new-job", "state": "RUNNING", "name": "new",
            "workdir": "/work/new",
        }]
        session_state["session"] = new_session
        panel._wx_jobs_set_session(new_session)
        assert pump_wx(
            lambda: controls["jobs"].GetItemCount() == 1
            and controls["jobs"].GetItemText(0) == "new-job"
        )

        select_job(panel)
        browser = controls["files_browser"]
        assert pump_wx(lambda: "new.txt" in _listing_names(browser)), (
            f"session={session_state['session'].get('id')!r}, "
            f"selected_job={panel._wx_jobs_state.get('selected_job')!r}, "
            f"path={browser._wx_remote_model.current_path!r}, "
            f"listing={_listing_names(browser)!r}, "
            f"old_list_calls={old_backend.list_calls}, "
            f"old_started={old_listing_counts['started']}, "
            f"old_returned={old_listing_counts['returned']}, "
            f"new_list_calls={new_backend.list_calls}, "
            f"old_listing_returned={old_listing_counts['returned']}, "
            f"old_completion_processed={old_completion_processed.is_set()}"
        )
        assert browser._wx_remote_model.current_path == "/work/new"

        release_old_listing.set()
        assert pump_wx(old_completion_processed.is_set)
        with old_listing_lock:
            assert old_listing_counts["returned"] == expected_old_listings

        assert browser._wx_remote_model.current_path == "/work/new"
        assert "new.txt" in _listing_names(browser)
        assert "old.txt" not in _listing_names(browser)
    finally:
        release_old_listing.set()
        close_frame(frame)
