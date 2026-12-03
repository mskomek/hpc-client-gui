"""Authentication modes for the disposable loopback SSH test server."""

from __future__ import annotations

import paramiko


class MockSSHAuthMixin:
    """Implement one explicitly configured SSH authentication method."""

    def configure_auth(self, public_key=None, interactive_response=None):
        self.authorized_public_key = public_key
        self.keyboard_interactive_response = interactive_response

    def get_allowed_auths(self, username):
        if self.authorized_public_key is not None:
            return "publickey"
        if self.keyboard_interactive_response is not None:
            return "keyboard-interactive"
        return "password"

    def check_auth_password(self, username, password):
        if self.get_allowed_auths(username) == "password":
            if username == self.username and password == self.password:
                return paramiko.AUTH_SUCCESSFUL
        return paramiko.AUTH_FAILED

    def check_auth_publickey(self, username, key):
        expected = self.authorized_public_key
        if expected is not None and username == self.username and key.asbytes() == expected.asbytes():
            return paramiko.AUTH_SUCCESSFUL
        return paramiko.AUTH_FAILED

    def check_auth_interactive(self, username, submethods):
        if self.keyboard_interactive_response is None or username != self.username:
            return paramiko.AUTH_FAILED
        return paramiko.InteractiveQuery("SSH Authentication", "", ("Password:", False))

    def check_auth_interactive_response(self, responses):
        if responses == [self.keyboard_interactive_response]:
            return paramiko.AUTH_SUCCESSFUL
        return paramiko.AUTH_FAILED
