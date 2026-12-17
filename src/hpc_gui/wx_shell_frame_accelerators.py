"""Install keyboard accelerators on the composed wx shell frame."""

from __future__ import annotations


def install_shell_frame_accelerators(
    wx, frame, notebook, lifecycle, session_state, dispatch
) -> None:
    """Bind notebook navigation and preference-backed shell shortcuts."""
    from hpc_gui.wx_shortcuts import (
        refresh_shell_accelerators,
        shell_accelerators,
        shell_bindings,
    )

    accelerator_ids: dict = {}
    accelerator_spec: list = []
    try:
        entries = []
        for tab_index in range(min(7, int(notebook.GetPageCount()))):
            command_id = wx.NewIdRef()
            accelerator_ids[int(command_id)] = tab_index

            def make_tab_handler(index=tab_index):
                def on_accelerator_tab(_event):
                    try:
                        if frame.IsBeingDeleted():
                            return
                        if 0 <= index < int(notebook.GetPageCount()):
                            notebook.SetSelection(index)
                    except Exception:
                        pass

                return on_accelerator_tab

            frame.Bind(wx.EVT_MENU, make_tab_handler(), id=int(command_id))
            accelerator_spec.append(
                (int(wx.ACCEL_CTRL), ord(str(tab_index + 1)), int(command_id))
            )
            entries.append(
                wx.AcceleratorEntry(
                    wx.ACCEL_CTRL, ord(str(tab_index + 1)), int(command_id)
                )
            )

        try:
            from hpc_gui.core.platform import current_os

            requested = shell_accelerators(wx, shell_bindings(current_os()))
        except Exception:
            requested = []
        used = {(flags, key) for flags, key, _command in accelerator_spec}
        help_available = any(
            command == "APP-HELP" and (flags, key) not in used
            for command, flags, key in requested
        )
        if not help_available:
            requested.insert(0, ("APP-HELP", int(wx.ACCEL_NORMAL), int(wx.WXK_F1)))

        def make_command_handler(command_id):
            def on_accelerator_command(_event):
                try:
                    if frame.IsBeingDeleted():
                        return
                    dispatch(command_id, frame, lifecycle, session_state)
                except Exception:
                    pass

            return on_accelerator_command

        for command, flags, key in requested:
            shortcut = (int(flags), int(key))
            if shortcut in used:
                continue
            used.add(shortcut)
            command_id = wx.NewIdRef()
            accelerator_ids[int(command_id)] = {
                "APP-HELP": "help",
                "APP-SETTINGS": "settings",
            }.get(command, command)
            frame.Bind(
                wx.EVT_MENU,
                make_command_handler(command),
                id=int(command_id),
            )
            entries.append(wx.AcceleratorEntry(flags, key, int(command_id)))
            accelerator_spec.append((int(flags), int(key), int(command_id)))
        frame.SetAcceleratorTable(wx.AcceleratorTable(entries))
    except Exception:
        pass

    frame._wx_shell_accel_ids = accelerator_ids
    frame._wx_shell_accel_spec = accelerator_spec
    frame._wx_shell_refresh_shortcuts = lambda: refresh_shell_accelerators(
        wx,
        frame,
        accelerator_ids,
        accelerator_spec,
        make_command_handler,
    )
