"""Disposable, fixed-destination SSH bastion for loopback acceptance only."""
from __future__ import annotations

import socket
import threading

import paramiko


class LoopbackBastion(paramiko.ServerInterface):
    def __init__(self, key, target_port, *, deny=False):
        self.key = key
        self.target = ("127.0.0.1", target_port)
        self.deny = deny
        self.requests = []
        self.errors = []
        self.stop = threading.Event()
        self.finished = threading.Event()
        self.listener = None
        self.transport = None
        self.thread = None

    def get_allowed_auths(self, username):
        return "publickey"

    def check_auth_publickey(self, username, key):
        return (paramiko.AUTH_SUCCESSFUL
                if username == "fixture-jump" and key == self.key
                else paramiko.AUTH_FAILED)

    def check_channel_direct_tcpip_request(self, chanid, origin, destination):
        self.requests.append(destination)
        if self.deny or destination != self.target:
            return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED
        return paramiko.OPEN_SUCCEEDED

    def __enter__(self):
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(1)
        self.listener.settimeout(5)
        self.port = self.listener.getsockname()[1]
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()
        return self

    def _serve(self):
        try:
            client, _ = self.listener.accept()
            with client:
                transport = paramiko.Transport(client)
                self.transport = transport
                try:
                    transport.add_server_key(paramiko.RSAKey.generate(2048))
                    transport.start_server(server=self)
                    channel = transport.accept(5)
                    if channel is None:
                        return
                    with channel, socket.create_connection(self.target, timeout=3) as peer:
                        peer.settimeout(0.02)
                        channel.settimeout(2)
                        while transport.is_active() and not self.stop.is_set():
                            if channel.closed:
                                break
                            if channel.recv_ready():
                                data = channel.recv(16384)
                                if not data:
                                    break
                                peer.sendall(data)
                            try:
                                data = peer.recv(16384)
                            except socket.timeout:
                                continue
                            if not data:
                                break
                            channel.sendall(data)
                finally:
                    transport.close()
        except (OSError, EOFError, paramiko.SSHException) as exc:
            if not self.stop.is_set():
                self.errors.append(str(exc))
        finally:
            self.finished.set()

    def __exit__(self, *args):
        self.stop.set()
        if self.transport is not None:
            self.transport.close()
        self.listener.close()
        self.thread.join(6)
        assert not self.thread.is_alive()
