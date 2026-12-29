"""The door between our servers (010, NFR-903).

Whoever starts stores on a server controls much of it. So both sides prove that they know the same
secret before anything is said, and everything is encrypted. There are no certificates that end or
that somebody else could give out. Each server has a secret of its own, so one that is broken into
opens no other.
"""

import hashlib
import hmac
import socket
import ssl
from typing import Any

CIPHER = "ECDHE-PSK-CHACHA20-POLY1305"  # also safe for old recordings if the secret leaks later
SHORTEST = 32
NAME = "store-builder"  # sent in the open, so it says nothing about the server


class DoorClosed(Exception):
    """The secret is missing or too weak. There is no way around it."""


def _strong(secret: str) -> str:
    if len(secret) < SHORTEST:
        raise DoorClosed(f"The secret between servers needs at least {SHORTEST} characters.")
    return secret


def secret_of(root: str, server_id: str) -> str:
    """The secret of one server. Nobody can work out `root` or another server's from it."""
    return hmac.new(
        _strong(root).encode(), f"store-builder/server/{server_id}".encode(), hashlib.sha256
    ).hexdigest()


def secrets_of(roots: str, server_id: str) -> list[str]:
    """HOSTING_SECRET while it is changed: the new one, a comma, and the old one."""
    return [secret_of(one, server_id) for one in roots.split(",")]


def _only_with_the_secret(context: ssl.SSLContext) -> ssl.SSLContext:
    # This one cipher needs the secret on both sides, so no other proof is asked for.
    context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_2
    context.set_ciphers(CIPHER)
    return context


def going_in(secret: str) -> ssl.SSLContext:
    """For the main server, which calls the others."""
    key = _strong(secret).encode()
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    context.set_psk_client_callback(lambda _: (NAME, key))
    return _only_with_the_secret(context)


def standing_guard(secret: str) -> ssl.SSLContext:
    """For the server that is called."""
    key = _strong(secret).encode()
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.set_psk_server_callback(lambda _: key)
    return _only_with_the_secret(context)


def keep_awake(connection: Any) -> None:
    """Asks every 10 seconds, after 30 silent ones, whether the other side is still there.

    A server that loses its power says nothing. Without this, a store would seem open for a long
    time, and on the other side its sandbox would stay.
    """
    connection.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
    connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, 30)
    connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, 10)
    connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 3)
    # The same while something is on its way. Only Linux knows this one.
    if hasattr(socket, "TCP_USER_TIMEOUT"):
        connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_USER_TIMEOUT, 60_000)
