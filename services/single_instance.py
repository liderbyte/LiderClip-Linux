"""Single-instance handling with a Linux abstract Unix socket.

The second launch sends a command ("toggle" / "show") to the running instance
and exits immediately. No Qt modules are needed, so it works with any PySide6
packaging.
"""

from __future__ import annotations

import os
import socket
import threading
from typing import Callable

_MAX_MESSAGE = 128


class SingleInstance:
    def __init__(self, name: str) -> None:
        # Abstract namespace socket: no file is created on disk.
        self.address = "\0" + name
        self._socket: socket.socket | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def notify(self, message: str = "toggle", timeout: float = 0.4) -> bool:
        """Send a message to a running instance. True when it was delivered."""
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        try:
            sock.connect(self.address)
            sock.sendall(message.encode("utf-8"))
            return True
        except OSError:
            return False
        finally:
            try:
                sock.close()
            except OSError:
                pass

    def listen(self, on_message: Callable[[str], None]) -> bool:
        """Start listening for messages from new launches."""
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.bind(self.address)
            sock.listen(8)
            sock.settimeout(0.5)
        except OSError:
            sock.close()
            return False
        self._socket = sock
        self._thread = threading.Thread(
            target=self._serve, args=(sock, on_message), name="liderclip-instance", daemon=True
        )
        self._thread.start()
        return True

    def _serve(self, sock: socket.socket, on_message: Callable[[str], None]) -> None:
        while not self._stop.is_set():
            try:
                conn, _ = sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                conn.settimeout(0.3)
                data = conn.recv(_MAX_MESSAGE)
                message = data.decode("utf-8", "ignore").strip() if data else "toggle"
                if message:
                    on_message(message)
            except OSError:
                pass
            finally:
                try:
                    conn.close()
                except OSError:
                    pass

    def close(self) -> None:
        self._stop.set()
        sock = self._socket
        self._socket = None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
        thread = self._thread
        self._thread = None
        if thread is not None and thread.is_alive():
            thread.join(timeout=1.0)


def instance_name(app_id: str) -> str:
    return f"{app_id}-{getattr(os, 'getuid', lambda: 0)()}"
