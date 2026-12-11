"""R16 regression: queued disconnect must not invalidate a new owner."""
from threading import Thread

import pytest

from hpc_gui.services.connection_controller import ConnectionState
from hpc_gui.wx_connection_model import WxConnectionModel, _controller_disconnect_cb
from test_wx_connection_real_ssh_r16 import _wait_for

wx = pytest.importorskip("wx")
pytestmark = [pytest.mark.gui, pytest.mark.wx, pytest.mark.regression]


@pytest.mark.parametrize("replacement", ["new-session", "connecting", "disconnected"])
def test_queued_transport_loss_rechecks_session_owner(replacement):
    app = wx.App.Get() or wx.App(False)
    model = WxConnectionModel()
    old_transport = object()
    new_transport = object()
    invalidated = []
    model._session_invalidated_hook = lambda: invalidated.append(True)
    model.controller.finish({"ssh": old_transport})
    callback = _controller_disconnect_cb(model, lambda: old_transport)

    # The worker sees its own live session and posts a wx event.
    worker = Thread(target=callback, args=("old reader stopped",))
    worker.start()
    worker.join(3)
    assert not worker.is_alive()
    assert model.controller.state == ConnectionState.CONNECTED

    # The UI changes ownership before the queued wx event is delivered.
    if replacement == "new-session":
        model.controller.finish({"ssh": new_transport})
    elif replacement == "connecting":
        model.controller.finish_disconnect()
        model.controller.begin_connect()
    else:
        model.controller.finish_disconnect()
    expected_state = model.controller.state
    expected_session = model.controller.session
    drained = []
    wx.CallAfter(lambda: drained.append(True))
    _wait_for(lambda: bool(drained))
    assert model.controller.state == expected_state
    assert model.controller.session is expected_session
    assert not invalidated
    assert app is not None
