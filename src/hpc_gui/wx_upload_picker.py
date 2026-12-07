"""Native multi-file picker used by the Files and Directories upload actions."""
from __future__ import annotations

import os

from hpc_gui.core.i18n import t


def pick_upload_files(wx, parent):
    """Return the chosen local paths, or ``None`` when cancelled.

    The picker opens in the user's home folder rather than the process's
    working directory, which for packaged builds is an install location.
    """
    dialog = wx.FileDialog(
        parent, t("ftp.upload_selected"), defaultDir=os.path.expanduser("~"),
        style=wx.FD_OPEN | wx.FD_MULTIPLE,
    )
    try:
        if dialog.ShowModal() != wx.ID_OK:
            return None
        return tuple(dialog.GetPaths())
    finally:
        dialog.Destroy()
