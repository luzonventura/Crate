"""API que la interfaz llama a través del puente de pywebview (``window.pywebview.api``).

Seguridad:

* pywebview expone a JavaScript todos los métodos públicos del objeto **y de sus atributos
  públicos**. Por eso todo el estado interno va en atributos con ``_``.
* Toda entrada se valida aquí. Nada llega a un shell.
* La contraseña de Soulseek se puede escribir pero nunca leer desde la interfaz.
* Solo se tocan archivos que la app conoce: los de tu carpeta de música y los que ha
  descargado Crate. Borrar es siempre enviar a la Papelera (se puede deshacer).
* Solo se abren en el navegador URLs https de una lista blanca de hosts.

Cada método devuelve ``{"ok": true, "data": ...}`` o ``{"ok": false, "error": "..."}``.
"""

from __future__ import annotations

import functools
import logging
import os
import re
import subprocess
import webbrowser
from collections.abc import Callable
from pathlib import Path
from typing import Any, ParamSpec, Protocol
from urllib.parse import urlsplit

from pydantic import BaseModel

from crate import __version__, library, overview
from crate.app.server import PLAYABLE, LocalServer
from crate.app.sync import SyncBusyError, SyncManager
from crate.engine import SyncError, SyncOptions
from crate.paths import MissingProgramError, find_program
from crate.playlist import PlaylistError
from crate.settings import SettingsError, SettingsStore
from crate.store import Store

log = logging.getLogger(__name__)

MAX_INPUT_LENGTH = 4096
MAX_LIMIT = 10_000
EXTERNAL_HOSTS = frozenset(
    {"open.spotify.com", "www.slsknet.org", "watsonbox.github.io", "github.com"}
)
RE_SPOTIFY_TRACK = re.compile(r"spotify:track:([A-Za-z0-9]{22})")
DECISIONS = {"same", "different"}


class WindowPort(Protocol):
    """Lo que el puente necesita de la ventana nativa (lo implementa ``desktop``)."""

    def pick_csv(self) -> str | None: ...

    def pick_folder(self, initial: str | None) -> str | None: ...

    def emit(self, event: dict[str, Any]) -> None: ...


class BridgeInputError(ValueError):
    pass


P = ParamSpec("P")
KNOWN_ERRORS = (
    BridgeInputError,
    SettingsError,
    SyncError,
    SyncBusyError,
    MissingProgramError,
    PlaylistError,
)


def _endpoint[**P](func: Callable[P, Any]) -> Callable[P, dict[str, Any]]:
    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> dict[str, Any]:
        try:
            data = func(*args, **kwargs)
        except KNOWN_ERRORS as exc:
            return {"ok": False, "error": str(exc)}
        except Exception:
            log.exception("error inesperado en el puente (%s)", func.__name__)
            return {"ok": False, "error": "Error inesperado. Revisa el registro de la app."}
        if isinstance(data, BaseModel):
            data = data.model_dump(mode="json")
        return {"ok": True, "data": data}

    return wrapper


def _text(value: object, name: str, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise BridgeInputError(f"Falta {name}.")
    if len(value) > MAX_INPUT_LENGTH:
        raise BridgeInputError(f"{name.capitalize()} es demasiado largo.")
    return value.strip()


def _flag(value: object) -> bool:
    if not isinstance(value, bool):
        raise BridgeInputError("Valor booleano no válido.")
    return value


def is_allowed_external(url: str) -> bool:
    parts = urlsplit(url)
    return parts.scheme == "https" and parts.hostname in EXTERNAL_HOSTS and not parts.username


class Api:
    def __init__(
        self,
        store: Store,
        settings: SettingsStore,
        sync: SyncManager,
        server: LocalServer,
        window: WindowPort | None = None,
        open_url: Callable[[str], object] = webbrowser.open,
        open_path: Callable[[Path], None] | None = None,
        reveal_path: Callable[[Path], None] | None = None,
    ) -> None:
        self._store = store
        self._settings = settings
        self._sync = sync
        self._server = server
        self._window = window
        self._open_url = open_url
        self._open_path = open_path or _open_with_system
        self._reveal_path = reveal_path or _reveal_in_explorer

    def _bind_window(self, window: WindowPort) -> None:
        self._window = window

    def _known_file(self, value: object) -> Path:
        """Un archivo de tu carpeta de música o descargado por Crate; si no, error."""
        raw = _text(value, "el archivo")
        path = Path(raw)
        if not path.is_absolute():
            raise BridgeInputError("Ruta no válida.")
        if not path.is_file():
            raise BridgeInputError("El archivo ya no está en su sitio.")
        music = self._settings.load().music_path
        if music and path.resolve().is_relative_to(music.resolve()):
            return path
        if any(library.same_file(d.path, path) for d in self._store.downloads().values()):
            return path
        raise BridgeInputError("Ese archivo no es de tu carpeta de música.")

    # --- Biblioteca ------------------------------------------------------------------------

    @_endpoint
    def get_overview(self) -> Any:
        return overview.build(self._store, self._settings)

    @_endpoint
    def import_playlist(self, path: object = None) -> Any:
        """Importa la exportación de Exportify (abre el diálogo si no llega ``path``)."""
        if self._sync.running:
            raise SyncBusyError("Espera a que termine la descarga para cambiar de playlist.")
        if path is None:
            if self._window is None:
                raise BridgeInputError("No hay ventana para elegir el archivo.")
            chosen = self._window.pick_csv()
            if chosen is None:
                return None  # cancelado
            path = chosen
        source = Path(_text(path, "el archivo"))
        if source.suffix.lower() != ".csv" or not source.is_file():
            raise BridgeInputError("Elige el archivo .csv que descargaste de Exportify.")
        if self._window is not None:
            # Ya hay archivo: la ventana enseña «Importando…» hasta que llegue el resultado.
            self._window.emit({"type": "importing", "name": source.stem})
        return self._store.import_playlist(source)

    @_endpoint
    def set_decision(self, key: object, path: object, decision: object) -> Any:
        """«¿Es la misma?» para una posible copia: ``same``, ``different`` o ``None``."""
        track_key = _text(key, "el track")
        file = _text(path, "el archivo")
        if decision is not None and decision not in DECISIONS:
            raise BridgeInputError("Decisión no válida.")
        self._store.set_decision(track_key, file, decision if isinstance(decision, str) else None)
        return None

    @_endpoint
    def audio_url(self, path: object) -> Any:
        file = self._known_file(path)
        if file.suffix.lower() not in PLAYABLE:
            raise BridgeInputError(
                f"Los {file.suffix.lower()} no se pueden escuchar dentro de la app."
            )
        return self._server.register(file)

    @_endpoint
    def reveal(self, path: object) -> Any:
        self._reveal_path(self._known_file(path))
        return None

    @_endpoint
    def recycle(self, path: object) -> Any:
        """Envía un archivo a la Papelera (p. ej. una copia repetida)."""
        file = self._known_file(path)
        if not library.send_to_recycle_bin(file):
            raise BridgeInputError("No se ha podido enviar a la Papelera.")
        downloads = self._store.downloads()
        kept = {k: d for k, d in downloads.items() if not library.same_file(d.path, file)}
        if len(kept) != len(downloads):
            self._store.save_downloads(kept)
        return None

    @_endpoint
    def open_music_dir(self) -> Any:
        music = self._settings.load().music_path
        if music is None or not music.is_dir():
            raise BridgeInputError("Primero elige tu carpeta de música.")
        self._open_path(music)
        return None

    @_endpoint
    def open_in_spotify(self, key: object) -> Any:
        track_key = _text(key, "el track")
        track = next((t for t in self._store.tracks() if t.key == track_key), None)
        match = RE_SPOTIFY_TRACK.fullmatch(track.spotify_uri) if track else None
        if match is None:
            raise BridgeInputError("Este track no tiene enlace de Spotify.")
        self._open_url(f"https://open.spotify.com/track/{match.group(1)}")
        return None

    # --- Descarga --------------------------------------------------------------------------

    @_endpoint
    def start_sync(self, options: object = None) -> Any:
        opts = options if isinstance(options, dict) else {}
        limit = opts.get("limit")
        if limit is not None and (
            isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_LIMIT
        ):
            raise BridgeInputError("El número de tracks no es válido.")
        return self._sync.start(
            SyncOptions(
                limit=limit,
                from_end=_flag(opts.get("from_end", False)),
                check_only=_flag(opts.get("check_only", False)),
            )
        )

    @_endpoint
    def stop_sync(self) -> Any:
        self._sync.stop()
        return None

    @_endpoint
    def sync_status(self) -> Any:
        return self._sync.status()

    @_endpoint
    def last_batch(self) -> Any:
        return self._store.last_batch()

    # --- Ajustes ---------------------------------------------------------------------------

    @_endpoint
    def get_settings(self) -> Any:
        return self._settings.public_view()

    @_endpoint
    def update_settings(self, changes: object) -> Any:
        if not isinstance(changes, dict) or not all(isinstance(k, str) for k in changes):
            raise BridgeInputError("Ajustes no válidos.")
        return self._settings.public_view(self._settings.update(changes))

    @_endpoint
    def choose_music_dir(self) -> Any:
        if self._window is None:
            raise BridgeInputError("No hay ventana para elegir la carpeta.")
        current = self._settings.load().music_dir or None
        chosen = self._window.pick_folder(current)
        if chosen is None:
            return None
        return self._settings.public_view(self._settings.update({"music_dir": chosen}))

    @_endpoint
    def set_account(self, user: object, password: object = None) -> Any:
        """Usuario de Soulseek y, si llega, la contraseña (``""`` la borra)."""
        name = _text(user, "el usuario", allow_empty=True)
        if password is not None and not isinstance(password, str):
            raise BridgeInputError("Contraseña no válida.")
        settings = self._settings.update({"soulseek_user": name})
        if password is not None:
            self._settings.set_password(password)
        return self._settings.public_view(settings)

    # --- Varios ----------------------------------------------------------------------------

    @_endpoint
    def open_external(self, url: object) -> Any:
        target = _text(url, "el enlace")
        if not is_allowed_external(target):
            raise BridgeInputError("Ese enlace no se puede abrir desde la app.")
        self._open_url(target)
        return None

    @_endpoint
    def open_data_dir(self) -> Any:
        self._store.root.mkdir(parents=True, exist_ok=True)
        self._open_path(self._store.root)
        return None

    @_endpoint
    def app_info(self) -> Any:
        return {
            "version": __version__,
            "data_dir": str(self._store.root),
            "tools": {name: find_program(name) is not None for name in TOOLS},
        }


TOOLS = ("sockseek", "ffmpeg", "ffprobe")


def _open_with_system(path: Path) -> None:
    os.startfile(path)  # noqa: S606 - solo Windows


def _reveal_in_explorer(path: Path) -> None:
    subprocess.Popen(["explorer", f"/select,{path}"])
