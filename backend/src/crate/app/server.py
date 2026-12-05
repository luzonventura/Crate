"""Servidor local: la interfaz de la app y el audio para escuchar los tracks.

La ventana carga la interfaz desde ``http://localhost:<puerto>`` y el reproductor pide el
audio a este mismo servidor.

Seguridad:

* Solo escucha en el loopback (``127.0.0.1`` y ``::1``), en un puerto aleatorio.
* La interfaz: solo archivos de su carpeta compilada, sin salir de ella.
* El audio: solo los archivos que la app ha registrado, cada uno detrás de un enlace con un
  token aleatorio de 128 bits. En la URL no hay rutas del disco ni forma de pedir otro.
* Solo ``GET`` y ``HEAD``, y la cabecera ``Host`` tiene que ser la suya (frente a *DNS
  rebinding* desde una web abierta en el navegador).
"""

from __future__ import annotations

import logging
import mimetypes
import re
import secrets
import socket
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

log = logging.getLogger(__name__)

HOST = "localhost"
# Lo que reproduce WebView2. AIFF no: esos archivos se abren con el reproductor del sistema.
PLAYABLE = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".flac": "audio/flac",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
    ".opus": "audio/ogg",
}
# Tipos de la interfaz compilada (mimetypes de Windows depende del registro).
_STATIC_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".json": "application/json",
    ".woff2": "font/woff2",
    ".woff": "font/woff",
}
_TOKEN_PATH = re.compile(r"/media/([A-Za-z0-9_-]{22,})(\.[a-z0-9]{2,5})?")
_RANGE = re.compile(r"bytes=(\d*)-(\d*)")
_CHUNK = 256 * 1024


class LocalServer:
    def __init__(self) -> None:
        self._files: dict[str, Path] = {}
        self._tokens: dict[Path, str] = {}
        self._static: Path | None = None
        self._lock = threading.Lock()
        self._server: ThreadingHTTPServer | None = None
        self._server6: ThreadingHTTPServer | None = None

    @property
    def port(self) -> int | None:
        return int(self._server.server_address[1]) if self._server else None

    @property
    def origin(self) -> str:
        with self._lock:
            self._ensure_started()
        return f"http://{HOST}:{self.port}"

    def serve_frontend(self, root: Path) -> str:
        """Sirve la interfaz compilada de ``root`` y devuelve su URL."""
        with self._lock:
            self._static = root.resolve()
        return f"{self.origin}/"

    def register(self, path: Path) -> str:
        """El enlace local de ``path`` (el mismo si ya estaba registrado)."""
        path = path.resolve()
        with self._lock:
            token = self._tokens.get(path)
            if token is None:
                token = secrets.token_urlsafe(16)
                self._tokens[path] = token
                self._files[token] = path
        return f"{self.origin}/media/{token}{path.suffix.lower()}"

    def lookup(self, token: str) -> Path | None:
        with self._lock:
            return self._files.get(token)

    def static_file(self, url_path: str) -> Path | None:
        with self._lock:
            root = self._static
        if root is None:
            return None
        relative = unquote(url_path).lstrip("/") or "index.html"
        try:
            candidate = (root / relative).resolve()
        except (OSError, ValueError):
            return None
        if not candidate.is_relative_to(root) or not candidate.is_file():
            return None
        return candidate

    def close(self) -> None:
        with self._lock:
            servers = [s for s in (self._server, self._server6) if s is not None]
            self._server = self._server6 = None
        for server in servers:
            server.shutdown()
            server.server_close()

    def _ensure_started(self) -> None:
        if self._server is not None:
            return
        handler = type("Handler", (_Handler,), {"app": self})
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        server.daemon_threads = True
        # «localhost» se resuelve primero a ::1 en Windows; si ahí no escucha nadie, cada
        # conexión tarda ~2 s en caer a 127.0.0.1. Se escucha también en el loopback IPv6.
        self._server6 = _ipv6_twin(handler, int(server.server_address[1]))
        self._server = server
        for each in (server, self._server6):
            if each is not None:
                threading.Thread(
                    target=each.serve_forever, name="crate-server", daemon=True
                ).start()


class _IPv6Server(ThreadingHTTPServer):
    address_family = socket.AF_INET6
    daemon_threads = True


def _ipv6_twin(handler: type[BaseHTTPRequestHandler], port: int) -> ThreadingHTTPServer | None:
    try:
        return _IPv6Server(("::1", port), handler)
    except OSError:  # sin IPv6 o el puerto ya está cogido en ::1: se sigue solo con IPv4
        log.debug("sin escucha en ::1 (puerto %s)", port)
        return None


class _Handler(BaseHTTPRequestHandler):
    app: LocalServer
    server_version = "Crate"
    sys_version = ""

    def do_GET(self) -> None:
        self._serve(body=True)

    def do_HEAD(self) -> None:
        self._serve(body=False)

    def log_message(self, format: str, *args: object) -> None:
        log.debug("servidor local: " + format, *args)

    def _fail(self, status: HTTPStatus) -> None:
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _serve(self, *, body: bool) -> None:
        port = self.app.port
        if port is None or self.headers.get("Host") not in {
            f"{HOST}:{port}",
            f"127.0.0.1:{port}",
        }:
            self._fail(HTTPStatus.FORBIDDEN)
            return
        url_path = self.path.split("?", 1)[0].split("#", 1)[0]
        if url_path.startswith("/media/"):
            match = _TOKEN_PATH.fullmatch(url_path)
            path = self.app.lookup(match.group(1)) if match else None
            mime = PLAYABLE.get(path.suffix.lower()) if path else None
            cache = "no-store"
        else:
            path = self.app.static_file(url_path)
            mime = _STATIC_TYPES.get(path.suffix.lower()) if path else None
            cache = "no-cache"
        if path is None:
            self._fail(HTTPStatus.NOT_FOUND)
            return
        mime = mime or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        self._send_file(path, mime, cache, body=body)

    def _send_file(self, path: Path, mime: str, cache: str, *, body: bool) -> None:
        try:
            size = path.stat().st_size
            handle = path.open("rb")
        except OSError:
            self._fail(HTTPStatus.NOT_FOUND)
            return

        with handle:
            start, end = 0, size - 1
            status = HTTPStatus.OK
            if requested := self.headers.get("Range"):
                parsed = _RANGE.fullmatch(requested.strip())
                if parsed is None or not (parsed.group(1) or parsed.group(2)):
                    self._fail(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                    return
                first, last = parsed.groups()
                if first:
                    start = int(first)
                    end = min(int(last), size - 1) if last else size - 1
                else:  # «los últimos N bytes»
                    start = max(0, size - int(last))
                if start > end or start >= size:
                    self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                status = HTTPStatus.PARTIAL_CONTENT

            length = end - start + 1
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(length))
            self.send_header("Accept-Ranges", "bytes")
            if status is HTTPStatus.PARTIAL_CONTENT:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Cache-Control", cache)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if not body:
                return
            handle.seek(start)
            remaining = length
            try:
                while remaining > 0:
                    chunk = handle.read(min(_CHUNK, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                # El reproductor corta la conexión al saltar a otro punto: es normal.
                return
