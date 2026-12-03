"""wx transport-loss delivery and session ownership validation."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    from hpc_gui.wx_connection_model import WxConnectionModel


def _controller_disconnect_cb(
    model: "WxConnectionModel",
    session_probe: Callable[[], Any] | None = None,
) -> Callable[[str], None]:
    """Build the transport-failure callback for sessions owned by ``model``.

    The SSH wrapper invokes this when its shell reader observes an
    unexpected transport death (idle or mid-operation). The controller must
    leave ``CONNECTED`` so the status indicator can never masquerade a dead
    transport as a live session. A stale callback from a superseded session
    (RECON-006/007) is dropped: it only fails the controller when the
    controller's current session still owns the reporting transport.
    Delivery is marshalled to the GUI thread when wx is available;
    otherwise the controller fails synchronously (headless/service use).
    """
    def _on_transport_failure(_reason: str) -> None:
        controller = getattr(model, "controller", None)
        if controller is None:
            return
        def _owns_session() -> bool:
            if session_probe is None:
                return True
            try:
                current = controller.session
                if not isinstance(current, dict):
                    return False
                owner = current.get("ssh")
                return owner is not None and owner is session_probe()
            except Exception:
                return False

        if not _owns_session():
            return

        def _apply() -> None:
            # Ownership can change after the worker posts CallAfter but
            # before the GUI thread delivers it. Revalidate at delivery.
            if not _owns_session():
                return
            invalidated = controller.session
            try:
                controller.fail()
            except Exception:
                pass
            owner_hook = getattr(model, "_session_invalidated_owner_hook", None)
            if callable(owner_hook):
                try:
                    owner_hook(invalidated)
                except Exception:
                    pass
                return
            hook = getattr(model, "_session_invalidated_hook", None)
            if callable(hook):
                try:
                    hook()
                except Exception:
                    pass

        try:
            import wx

            app_alive = wx.App.Get() is not None
            try:
                on_main_thread = bool(wx.IsMainThread())
            except Exception:
                on_main_thread = True
        except Exception:
            app_alive = False
            on_main_thread = True
        try:
            if app_alive and not on_main_thread:
                wx.CallAfter(_apply)
            else:
                _apply()
        except Exception:
            pass

    return _on_transport_failure
