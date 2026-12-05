"""Ventana de escritorio (pywebview, con WebView2 en Windows).

Uso::

    uv run crate-app                                        # interfaz compilada
    CRATE_DEV_URL=http://localhost:5173 uv run crate-app    # contra el servidor de Vite

Seguridad de la ventana:

* Solo carga la interfaz local (o, en desarrollo, un servidor en localhost). Nunca una web
  remota: la página tiene acceso al puente con Python.
* Sin URLs ``file://``, sin descargas y sin abrir enlaces por su cuenta: los enlaces externos
  pasan por ``Api.open_external``, que aplica una lista blanca.
* La ruta real de un archivo soltado solo la conoce Python.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlsplit

from crate import APP_NAME
from crate.app.context import AppContext, create_app

log = logging.getLogger(__name__)

APP_USER_MODEL_ID = "Crate.Desktop"
EVENT_NAME = "crate:event"
CSV_FILE_TYPES = ("Exportify (*.csv)",)
BACKGROUND = "#0B0A0E"
_DEV_HOSTS = {"localhost", "127.0.0.1"}


class NativeWindow(Protocol):
    """Lo que se usa de ``webview.Window`` (permite testear sin interfaz gráfica)."""

    def create_file_dialog(self, *args: Any, **kwargs: Any) -> Any: ...

    def run_js(self, script: str) -> Any: ...


def icon_path() -> Path | None:
    candidates = [Path(__file__).with_name("assets") / "crate.ico"]
    if bundle := getattr(sys, "_MEIPASS", None):
        candidates.insert(0, Path(bundle) / "crate" / "app" / "assets" / "crate.ico")
    return next((p for p in candidates if p.is_file()), None)


def set_taskbar_identity() -> None:
    """Icono y grupo propios en la barra de tareas (si no, Windows la agrupa con Python)."""
    if sys.platform != "win32":
        return
    import ctypes

    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except (AttributeError, OSError):
        log.debug("no se pudo fijar el AppUserModelID")


def frontend_entry() -> Path:
    """``index.html`` de la interfaz compilada."""
    candidates = []
    if override := os.environ.get("CRATE_FRONTEND_DIR"):
        candidates.append(Path(override))
    if bundle := getattr(sys, "_MEIPASS", None):
        candidates.append(Path(bundle) / "frontend")
    candidates.append(Path(__file__).resolve().parents[4] / "frontend" / "dist")
    for directory in candidates:
        if (directory / "index.html").is_file():
            return directory / "index.html"
    raise FileNotFoundError("Falta la interfaz compilada: ejecuta `npm run build` en frontend/.")


def dev_url() -> str | None:
    url = os.environ.get("CRATE_DEV_URL")
    if not url:
        return None
    parts = urlsplit(url)
    if parts.scheme != "http" or parts.hostname not in _DEV_HOSTS:
        raise ValueError("CRATE_DEV_URL solo puede apuntar a http://localhost")
    return url


def event_script(event: dict[str, Any]) -> str:
    # JSON es un literal válido de JavaScript: los datos (títulos, artistas…) no pueden romper
    # la cadena ni inyectar código.
    payload = json.dumps(event, ensure_ascii=True)
    return f"window.dispatchEvent(new CustomEvent({json.dumps(EVENT_NAME)}, {{detail: {payload}}}))"


class DesktopWindow:
    """Implementa ``WindowPort`` del puente y reenvía los eventos a la página."""

    def __init__(self, window: NativeWindow, open_dialog: int, folder_dialog: int) -> None:
        self._window = window
        self._open = open_dialog
        self._folder = folder_dialog

    def pick_csv(self) -> str | None:
        result = self._window.create_file_dialog(
            self._open, allow_multiple=False, file_types=CSV_FILE_TYPES
        )
        return str(result[0]) if result else None

    def pick_folder(self, initial: str | None) -> str | None:
        result = self._window.create_file_dialog(self._folder, directory=initial or "")
        if not result:
            return None
        return str(result if isinstance(result, str) else result[0])

    def emit(self, event: dict[str, Any]) -> None:
        try:
            self._window.run_js(event_script(event))
        except Exception:  # noqa: BLE001 - la ventana puede estar cerrándose
            log.debug("no se pudo enviar un evento a la ventana")


def handle_drop(event: dict[str, Any], ctx: AppContext, emit: Any) -> None:
    """Soltar el .csv de Exportify en la ventana lo importa."""
    files = (event.get("dataTransfer") or {}).get("files") or []
    raw = [f.get("pywebviewFullPath") for f in files if isinstance(f, dict)]
    paths = [p for p in raw if isinstance(p, str) and p]
    if len(paths) != 1:
        emit({"type": "error", "error": "Suelta un único archivo .csv de Exportify."})
        return
    result = ctx.api.import_playlist(paths[0])
    if result["ok"]:
        emit({"type": "playlist_imported", "playlist": result["data"]})
    else:
        emit({"type": "error", "error": result["error"]})


def run(context: AppContext | None = None) -> None:
    import webview
    from webview.dom import DOMEventHandler

    webview.settings["ALLOW_FILE_URLS"] = False
    webview.settings["ALLOW_DOWNLOADS"] = False
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = False
    webview.settings["OPEN_DEVTOOLS_IN_DEBUG"] = True

    set_taskbar_identity()
    ctx = context or create_app()
    url = dev_url() or ctx.server.serve_frontend(frontend_entry().parent)
    window = webview.create_window(
        APP_NAME,
        url,
        js_api=ctx.api,
        width=1240,
        height=860,
        min_size=(720, 560),
        background_color=BACKGROUND,
        text_select=True,
    )
    if window is None:
        return
    desktop = DesktopWindow(window, webview.FileDialog.OPEN, webview.FileDialog.FOLDER)
    ctx.api._bind_window(desktop)
    unsubscribe = ctx.sync.subscribe(desktop.emit)

    def on_loaded() -> None:
        # Los manejadores DOM se pierden al recargar la página: se registran en cada carga.
        doc = window.dom.document
        doc.events.dragover += DOMEventHandler(lambda _e: None, True, True, debounce=500)  # type: ignore[arg-type]
        doc.events.drop += DOMEventHandler(  # type: ignore[arg-type]
            lambda e: handle_drop(e, ctx, desktop.emit), True, True
        )

    def on_closed() -> None:
        unsubscribe()
        ctx.close()

    window.events.loaded += on_loaded
    window.events.closed += on_closed
    icon = icon_path()
    webview.start(
        debug=bool(os.environ.get("CRATE_DEBUG")),
        private_mode=True,
        icon=str(icon) if icon else None,
    )


def main() -> None:
    run()
