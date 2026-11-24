import unittest

import pytest

from hpc_gui.services.terminal_bridge import TerminalBridge


class _FakeSsh:
    def __init__(self):
        self.inputs = []
        self.sizes = []
        self.output_activations = 0

    def send_shell_input(self, text):
        self.inputs.append(text)
        return True

    def resize_shell_pty(self, columns, rows):
        self.sizes.append((columns, rows))

    def activate_shell_output(self):
        self.output_activations += 1


@pytest.mark.unit
@pytest.mark.qt
class TerminalBridgeTests(unittest.TestCase):
    def test_orders_events_and_detach_is_idempotent(self):
        bridge = TerminalBridge()
        ssh = _FakeSsh()
        output = []
        states = []
        bridge.output.connect(output.append)
        bridge.state_changed.connect(states.append)

        bridge.attach(ssh)
        bridge.receive_output("one")
        bridge.send_input("two")
        bridge.resize(80, 24)
        bridge.detach()
        bridge.detach()
        bridge.send_input("ignored")

        self.assertEqual(output, ["one"])
        self.assertEqual(states, ["open", "closed"])
        self.assertEqual(ssh.inputs, ["two"])
        self.assertEqual(ssh.sizes, [(80, 24)])

    def test_startup_output_activates_after_terminal_ready(self):
        bridge = TerminalBridge()
        ssh = _FakeSsh()

        bridge.attach(ssh)
        self.assertEqual(ssh.output_activations, 0)

        bridge.terminal_ready()
        self.assertEqual(ssh.output_activations, 1)

    def test_attach_after_terminal_ready_activates_startup_output(self):
        bridge = TerminalBridge()
        ssh = _FakeSsh()

        bridge.terminal_ready()
        bridge.attach(ssh)

        self.assertEqual(ssh.output_activations, 1)


if __name__ == "__main__":
    unittest.main()
