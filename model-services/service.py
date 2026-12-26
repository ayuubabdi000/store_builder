"""One private web service for one model. Uses only what Python already has."""

import hmac
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MOST_BODY = 8 * 1024 * 1024
LAST_WORDS = 2  # seconds in which a refused caller can finish sending


class BadRequest(Exception):
    """The request can never work, so sending it again is pointless."""


class Service:
    """Answers POST requests that carry the token. One runs at a time, because a GPU is shared."""

    def __init__(self, name, port, token, actions):
        self.name, self.port, self.token, self.actions = name, port, token, actions
        self.last_used, self.answered, self.failed = time.time(), 0, 0
        self.turn = threading.Lock()
        service = self

        class Handler(BaseHTTPRequestHandler):
            timeout = 60

            def do_GET(self):
                self.reply(*((200, b"ok") if self.path == "/health" else (404, b"")))

            def do_POST(self):
                sent = self.headers.get("Authorization", "").encode()
                if not hmac.compare_digest(sent, f"Bearer {service.token}".encode()):
                    return self.refuse(401)
                action = service.actions.get(self.path)
                if action is None:
                    return self.refuse(404)
                try:
                    size = int(self.headers.get("Content-Length", ""))
                except ValueError:
                    return self.refuse(400)
                if not 0 < size <= MOST_BODY:
                    return self.refuse(413)
                try:
                    body = json.loads(self.rfile.read(size))
                    with service.turn:
                        service.last_used = started = time.time()
                        kind, answer = action(body)
                        service.last_used = time.time()
                except (BadRequest, KeyError, TypeError, ValueError) as error:
                    service.failed += 1
                    print(f"{service.name}: refused a request ({type(error).__name__})")
                    return self.reply(422)
                except Exception as error:
                    service.failed += 1
                    print(f"{service.name}: failed ({type(error).__name__}: {str(error)[:200]})")
                    return self.reply(500)
                service.answered += 1
                print(f"{service.name}: answered in {time.time() - started:.0f} seconds")
                self.reply(200, answer, kind)

            def refuse(self, status):
                """Answers before the request was read. Hanging up at once could destroy the answer."""
                self.reply(status)
                until = time.time() + LAST_WORDS
                try:
                    self.connection.shutdown(socket.SHUT_WR)
                    self.connection.settimeout(LAST_WORDS)
                    while time.time() < until and self.rfile.read1(65536):
                        pass
                except OSError:
                    pass  # the caller is gone

            def reply(self, status, body=b"", kind="text/plain"):
                self.close_connection = True
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", kind)
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(body)
                except OSError:
                    print(f"{service.name}: the app stopped waiting")

            def log_message(self, *_):
                """Requests are never logged, because they hold the owner's texts."""

        # Only this computer can reach it directly. Everyone else comes through the tunnel.
        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
