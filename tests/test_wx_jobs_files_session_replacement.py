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
def test_session_replacement_ignores_late_files_listing():
    old_listing_started = Event()
    release_old_listing = Event()
    old_listing_returned = Event()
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
                old_listing_returned.set()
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

        select_job(panel)
        controls["notebook"].SetSelection(4)
        assert pump_wx(old_listing_started.is_set)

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
        controls["notebook"].SetSelection(4)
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
            f"old_listing_returned={old_listing_returned.is_set()}"
        )
        assert browser._wx_remote_model.current_path == "/work/new"

        with old_listing_lock:
            expected_old_returns = old_listing_counts["started"]
        assert expected_old_returns >= 1
        release_old_listing.set()
        assert pump_wx(
            lambda: old_listing_counts["returned"] >= expected_old_returns
        )
        pump_wx(lambda: False, rounds=8)

        assert browser._wx_remote_model.current_path == "/work/new"
        assert "new.txt" in _listing_names(browser)
        assert "old.txt" not in _listing_names(browser)
    finally:
        release_old_listing.set()
        close_frame(frame)
