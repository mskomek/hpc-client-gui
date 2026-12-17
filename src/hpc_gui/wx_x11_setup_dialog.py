"""X11 setup guide dialog (piece 3).

wxPython only. Explains X11 to first-time users with three sections:
this computer's X server, the cluster side, and how to use it. All links
go through ``wx.LaunchDefaultBrowser``; all URLs live in
``services.x11_setup_links``. Text building lives in the wx-free
``wx_x11_setup_content`` module; this module owns only widgets, DIP-aware
sizing and the worker-thread status load.
"""

from __future__ import annotations

import logging
import threading

from hpc_gui.core.i18n import t
from hpc_gui.wx_x11_setup_content import (
    build_howto_lines,
    build_local_lines,
    current_x11_platform,
    describe_local_state,
    download_url_for_platform,
)

_log = logging.getLogger(__name__)


class WxX11SetupDialog:
    """Modal X11 setup guide; thin wrapper around a ``wx.Dialog``."""

    def __init__(self, parent, *, platform: str | None = None) -> None:
        try:
            import wx
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("wxPython is not installed") from exc
        self._wx = wx
        self._parent = parent
        self._platform = platform or current_x11_platform()
        self._closed = False
        self._token = 0
        self.dlg = wx.Dialog(parent, title=t("x11setup.title"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        root = wx.BoxSizer(wx.VERTICAL)
        scrolled = wx.ScrolledWindow(self.dlg, style=wx.VSCROLL)
        scrolled.SetScrollRate(self._dip(8), self._dip(8))
        self.scrolled = scrolled
        content = wx.BoxSizer(wx.VERTICAL)

        self.local_title = wx.StaticText(scrolled, label="")
        content.Add(self.local_title, 0, wx.ALL, self._dip(8))
        self.local_body = wx.StaticText(scrolled, label="")
        content.Add(self.local_body, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, self._dip(8))
        self.local_details = wx.StaticText(scrolled, label="")
        try:
            smaller = self.local_details.GetFont()
            smaller.SetPointSize(max(1, smaller.GetPointSize() - 1))
            self.local_details.SetFont(smaller)
        except Exception as exc:
            _log.warning("X11: details font failed (%s: %s)", exc.__class__.__name__, exc)
        content.Add(self.local_details, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, self._dip(8))

        self.cluster_title = wx.StaticText(scrolled, label=t("x11setup.cluster_title"))
        content.Add(self.cluster_title, 0, wx.ALL, self._dip(8))
        self.cluster_body = wx.StaticText(scrolled, label=t("x11setup.cluster_body"))
        content.Add(self.cluster_body, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, self._dip(8))

        self.howto_title = wx.StaticText(scrolled, label=t("x11setup.howto_title"))
        content.Add(self.howto_title, 0, wx.ALL, self._dip(8))
        self.howto_body = wx.StaticText(scrolled, label="")
        content.Add(self.howto_body, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, self._dip(8))

        scrolled.SetSizer(content)
        root.Add(scrolled, 1, wx.EXPAND | wx.ALL, self._dip(8))

        buttons = wx.BoxSizer(wx.HORIZONTAL)
        self.btn_open = wx.Button(self.dlg, label=t("x11setup.open_download"))
        self.btn_check = wx.Button(self.dlg, label=t("x11setup.check_again"))
        self.btn_close = wx.Button(self.dlg, label=t("common.close"))
        buttons.Add(self.btn_open, 0, wx.RIGHT, self._dip(8))
        buttons.Add(self.btn_check, 0, wx.RIGHT, self._dip(8))
        buttons.Add(self.btn_close, 0)
        root.Add(buttons, 0, wx.ALIGN_RIGHT | wx.ALL, self._dip(8))
        self.dlg.SetSizer(root)

        self.btn_open.Bind(wx.EVT_BUTTON, lambda _e: self.open_download_page())
        self.btn_check.Bind(wx.EVT_BUTTON, lambda _e: self.refresh())
        self.btn_close.Bind(wx.EVT_BUTTON, lambda _e: self.dlg.EndModal(wx.ID_OK))
        try:
            self.dlg.Bind(wx.EVT_DPI_CHANGED, self._on_dpi_changed)
        except Exception as exc:
            _log.warning("X11: DPI handler bind failed (%s: %s)", exc.__class__.__name__, exc)
        try:
            self.dlg.Bind(wx.EVT_SIZE, self._on_size)
        except Exception as exc:
            _log.warning("X11: size handler bind failed (%s: %s)", exc.__class__.__name__, exc)

        self._fit_to_display(initial=True)
        try:
            self.dlg.CentreOnParent()
        except Exception as exc:
            _log.warning("X11: centre failed (%s: %s)", exc.__class__.__name__, exc)
        self._load_async()

    # ---------- sizing (DIP-aware, like the connection dialog) ----------

    def _dip(self, value: int) -> int:
        try:
            return int(self.dlg.FromDIP(value))
        except Exception:
            return int(value)

    def _fit_to_display(self, *, initial: bool = False) -> None:
        wx = self._wx
        try:
            from hpc_gui.wx_connection_dialog_geometry import dialog_work_area
        except Exception as exc:
            _log.warning("X11: geometry helper import failed (%s: %s)", exc.__class__.__name__, exc)
            return
        try:
            area = dialog_work_area(wx, self.dlg, self._parent)
        except Exception as exc:
            _log.warning("X11: work area lookup failed (%s: %s)", exc.__class__.__name__, exc)
            return
        try:
            margin = min(self._dip(12), max(0, (min(area.width, area.height) - 1) // 2))
            width = max(1, min(self._dip(620), area.width - 2 * margin))
            height = max(1, min(self._dip(520), area.height - 2 * margin))
            minimum = (min(self._dip(420), width), min(self._dip(300), height))
            self.dlg.SetMinSize(wx.Size(*minimum))
            self.dlg.SetMaxSize(wx.Size(max(1, area.width - 2 * margin), max(1, area.height - 2 * margin)))
            if initial:
                self.dlg.SetSize(wx.Size(width, height))
            self._rewrap()
            self.dlg.Layout()
        except Exception as exc:
            _log.warning("X11: fit to display failed (%s: %s)", exc.__class__.__name__, exc)

    def _rewrap(self) -> None:
        try:
            width = max(200, self.dlg.GetClientSize().width - 2 * self._dip(16))
        except Exception as exc:
            _log.warning("X11: rewrap measure failed (%s: %s)", exc.__class__.__name__, exc)
            return
        for widget in (self.local_body, self.local_details, self.cluster_body, self.howto_body):
            try:
                widget.Wrap(width)
            except Exception as exc:
                _log.warning("X11: wrap failed (%s: %s)", exc.__class__.__name__, exc)

    def _on_dpi_changed(self, event) -> None:
        try:
            event.Skip()
        except Exception:
            pass
        try:
            self._wx.CallAfter(self._after_dpi_change)
        except Exception as exc:
            _log.warning("X11: DPI refit schedule failed (%s: %s)", exc.__class__.__name__, exc)

    def _after_dpi_change(self) -> None:
        if self._closed:
            return
        try:
            self.scrolled.SetScrollRate(self._dip(8), self._dip(8))
        except Exception as exc:
            _log.warning("X11: DPI scroll rate failed (%s: %s)", exc.__class__.__name__, exc)
        self.refresh_labels()
        self._fit_to_display()

    def _on_size(self, event) -> None:
        try:
            event.Skip()
        except Exception:
            pass
        try:
            self._wx.CallAfter(self._rewrap)
        except Exception as exc:
            _log.warning("X11: rewrap schedule failed (%s: %s)", exc.__class__.__name__, exc)

    # ---------- content ----------

    def open_download_page(self) -> bool:
        """Open the relevant download page; return browser call result."""
        url = download_url_for_platform(self._platform)
        if not url:
            return False
        try:
            return bool(self._wx.LaunchDefaultBrowser(url))
        except Exception as exc:
            _log.warning("X11: browser open failed (%s: %s)", exc.__class__.__name__, exc)
            return False

    def refresh(self) -> None:
        """Re-read the local X server state on a worker thread."""
        self._load_async()

    def refresh_labels(self) -> None:
        """Retranslate the static labels (DPI change / language switch)."""
        try:
            self.dlg.SetTitle(t("x11setup.title"))
            self.local_title.SetLabel(t("x11setup.local_title"))
            self.cluster_title.SetLabel(t("x11setup.cluster_title"))
            self.cluster_body.SetLabel(t("x11setup.cluster_body"))
            self.howto_title.SetLabel(t("x11setup.howto_title"))
            self.btn_open.SetLabel(t("x11setup.open_download"))
            self.btn_check.SetLabel(t("x11setup.check_again"))
            self.btn_close.SetLabel(t("common.close"))
        except Exception as exc:
            _log.warning("X11: label refresh failed (%s: %s)", exc.__class__.__name__, exc)

    def _load_async(self) -> None:
        """Show Checking… now; read the status off the GUI thread."""
        self._token += 1
        token = self._token
        try:
            self.refresh_labels()
            self.local_body.SetLabel(t("x11setup.checking"))
            self.local_details.SetLabel("")
            self.howto_body.SetLabel("\n".join(build_howto_lines(t)))
            self._rewrap()
        except Exception as exc:
            _log.warning("X11: checking state failed (%s: %s)", exc.__class__.__name__, exc)
        try:
            thread = threading.Thread(
                target=self._read_in_background,
                args=(token,),
                name="hpc_gui_x11_status",
                daemon=True,
            )
            thread.start()
        except Exception as exc:
            _log.warning("X11: status thread failed (%s: %s)", exc.__class__.__name__, exc)

    def _read_in_background(self, token: int) -> None:
        """Worker thread: disk I/O stays off the GUI thread by design."""
        try:
            state = describe_local_state(self._platform)
        except Exception as exc:
            _log.warning("X11: status read failed (%s: %s)", exc.__class__.__name__, exc)
            state = {"platform": self._platform}
        try:
            self._wx.CallAfter(self._apply_state, state, token)
        except Exception as exc:
            _log.warning("X11: apply schedule failed (%s: %s)", exc.__class__.__name__, exc)

    def _apply_state(self, state: dict, token: int) -> None:
        """GUI thread: apply a worker result unless stale or closed."""
        if self._closed or token != self._token:
            return
        try:
            if self.dlg.IsBeingDeleted():
                return
        except Exception as exc:
            _log.warning("X11: deleted check failed (%s: %s)", exc.__class__.__name__, exc)
            return
        try:
            self.refresh_labels()
            self.howto_body.SetLabel("\n".join(build_howto_lines(t)))
            body_lines, details = build_local_lines(self._platform, state, t)
            self.local_body.SetLabel("\n".join(body_lines))
            self.local_details.SetLabel(details or "")
        except Exception as exc:
            _log.warning("X11: apply labels failed (%s: %s)", exc.__class__.__name__, exc)
            return
        try:
            # Button visibility changed with the platform/state: refit so no
            # gap is left behind and wrapped text follows the dialog width.
            needs_download = download_url_for_platform(self._platform) is not None
            if self._platform == "windows" and state.get("available"):
                needs_download = False
            self.btn_open.Show(needs_download)
            self._rewrap()
            self.dlg.Layout()
            self.dlg.Fit()
            self._fit_to_display()
        except Exception as exc:
            _log.warning("X11: apply layout failed (%s: %s)", exc.__class__.__name__, exc)

    def ShowModal(self):  # pragma: no cover - thin wx passthrough
        return self.dlg.ShowModal()

    def Destroy(self) -> None:  # pragma: no cover - thin wx passthrough
        self._closed = True
        self._token += 1
        try:
            self.dlg.Destroy()
        except Exception as exc:
            _log.warning("X11: destroy failed (%s: %s)", exc.__class__.__name__, exc)


def show_x11_setup_dialog(parent, *, platform: str | None = None):
    """Open the modal X11 setup guide and return the wx result code."""
    dialog = WxX11SetupDialog(parent, platform=platform)
    try:
        return dialog.ShowModal()
    finally:
        dialog.Destroy()


__all__ = [
    "WxX11SetupDialog",
    "current_x11_platform",
    "describe_local_state",
    "download_url_for_platform",
    "show_x11_setup_dialog",
]
