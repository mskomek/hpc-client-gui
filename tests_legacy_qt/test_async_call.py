from types import SimpleNamespace

import pytest

from hpc_gui.ui.async_call import AsyncCall

pytestmark = pytest.mark.qt


class _DeletedSignal:
    def emit(self, *_args):
        raise RuntimeError("Signal source has been deleted")


@pytest.mark.unit
@pytest.mark.resource
def test_late_async_result_after_signal_deletion_is_ignored():
    call = AsyncCall("token", lambda: "result")
    call.signals = SimpleNamespace(finished=_DeletedSignal(), failed=_DeletedSignal())

    call.run()
