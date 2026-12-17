"""Public wx conflict dialog entry point."""

from __future__ import annotations


def create_wx_transfer_conflict_dialog(parent, files, item, *, metadata=None):
    """Create the shared dialog with legacy scope adapters exposed."""
    from hpc_gui.wx_transfer_workspace import create_transfer_conflict_dialog

    return create_transfer_conflict_dialog(parent, files, item, metadata=metadata)


__all__ = ["create_wx_transfer_conflict_dialog"]
