"""Reserved "all"/"other" filter tabs keep translated labels after a rebuild (F16)."""

import time

import pytest

from hpc_gui.core.i18n import t

pytestmark = [pytest.mark.gui, pytest.mark.wx]


def test_filter_tabs_are_labelled_initially_and_after_provider_refresh(wx_app):
    wx = pytest.importorskip("wx")
    from mock_hpc_files import MockRemoteFilesBackend

    from hpc_gui.wx_remote_files import WxRemoteDirectoryModel
    from hpc_gui.wx_remote_files_view import show_remote_files

    backend = MockRemoteFilesBackend()
    show_remote_files(model=WxRemoteDirectoryModel("/"), loader=backend.iterdir_entries, operation=backend.operation)
    frame = [w for w in wx.GetTopLevelWindows() if hasattr(w, "_wx_remote_controls")][-1]
    try:
        controls = frame._wx_remote_controls
        deadline = time.monotonic() + 3
        while controls["listing"].GetItemCount() == 0 and time.monotonic() < deadline:
            wx_app.ProcessPendingEvents()
            wx.MilliSleep(5)
        filter_nb = controls["listing"].GetParent().GetChildren()[0]
        assert isinstance(filter_nb, wx.Notebook)

        def labels():
            return [filter_nb.GetPageText(i) for i in range(filter_nb.GetPageCount())]

        expected_first, expected_last = t("dirs.tab_all"), t("dirs.tab_other")
        assert labels()[0] == expected_first and labels()[-1] == expected_last
        controls["refresh_provider_filters"]()
        assert labels()[0] == expected_first and labels()[-1] == expected_last
        assert all(labels())
    finally:
        frame.Destroy()
