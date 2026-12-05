"""Lo que Crate recuerda entre sesiones, en la carpeta de datos (ver ``crate.paths``).

    playlist.csv       la playlist importada (copia de la exportación de Exportify)
    playlist.json      su nombre y cuándo se importó
    downloads.json     lo que ha descargado Crate: clave del track -> archivo y calidad
    decisions.json     lo que respondiste en «¿Es la misma?»
    failures.json      por qué no se encontró cada track la última vez
    last_batch.json    resumen de la última descarga
    cache/library.json etiquetas de los archivos de tu carpeta (para no releerlas)
    logs/              registros de Sockseek de cada descarga y de la app

Todo se escribe de forma atómica (archivo temporal + reemplazo): si la app se cierra a
mitad, el archivo anterior sigue entero.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from crate.naming import Category
from crate.playlist import PlaylistError, Track, read_exportify


class Download(BaseModel):
    category: Category
    is_mp3: bool = False
    path: str  # ruta absoluta del archivo
    quality: str  # «WAV 24-bit 44.1 kHz (de FLAC)», «MP3 320 kbps»
    file_duration: int = 0
    search_mode: str = ""
    source_name: str = ""  # nombre del archivo en Soulseek
    date: str = ""


class PlaylistInfo(BaseModel):
    name: str
    imported_at: str
    tracks: int


class BatchItem(BaseModel):
    key: str
    name: str  # nombre del archivo guardado, o «Artistas - Nombre» si no se consiguió
    category: Category | None = None
    is_mp3: bool = False
    quality: str = ""
    replaced_mp3: bool = False
    reason: str = ""
    attempts: list[str] = []


class Batch(BaseModel):
    started: str
    finished: str | None = None
    status: str  # running | done | stopped
    searched: int
    downloaded: list[BatchItem] = []
    missing: list[BatchItem] = []


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.stem}-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
        Path(tmp).replace(path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except (OSError, ValueError):
        # Un archivo roto no debe impedir arrancar.
        return default


class Store:
    def __init__(self, root: Path) -> None:
        self.root = root
        self._lock = threading.RLock()

    # --- rutas ----------------------------------------------------------------------------

    @property
    def playlist_csv(self) -> Path:
        return self.root / "playlist.csv"

    @property
    def library_cache(self) -> Path:
        return self.root / "cache" / "library.json"

    @property
    def logs_dir(self) -> Path:
        return self.root / "logs"

    def _file(self, name: str) -> Path:
        return self.root / name

    # --- playlist -------------------------------------------------------------------------

    def import_playlist(self, source: Path) -> PlaylistInfo:
        tracks = read_exportify(source)  # valida antes de copiar
        with self._lock:
            self.root.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, self.playlist_csv)
            info = PlaylistInfo(name=source.stem, imported_at=now(), tracks=len(tracks))
            write_json(self._file("playlist.json"), info.model_dump())
        return info

    def playlist_info(self) -> PlaylistInfo | None:
        raw = read_json(self._file("playlist.json"), None)
        if raw is None or not self.playlist_csv.is_file():
            return None
        try:
            return PlaylistInfo.model_validate(raw)
        except ValidationError:
            return None

    def tracks(self) -> list[Track]:
        if not self.playlist_csv.is_file():
            return []
        try:
            return read_exportify(self.playlist_csv)
        except PlaylistError:
            return []

    # --- descargas ------------------------------------------------------------------------

    def downloads(self) -> dict[str, Download]:
        raw = read_json(self._file("downloads.json"), {})
        result = {}
        for key, value in raw.items() if isinstance(raw, dict) else []:
            try:
                result[key] = Download.model_validate(value)
            except ValidationError:
                continue
        return result

    def save_downloads(self, downloads: dict[str, Download]) -> None:
        with self._lock:
            write_json(
                self._file("downloads.json"), {k: v.model_dump() for k, v in downloads.items()}
            )

    # --- decisiones («¿Es la misma?») --------------------------------------------------------

    def decisions(self) -> dict[str, dict[str, str]]:
        raw = read_json(self._file("decisions.json"), {})
        return raw if isinstance(raw, dict) else {}

    def set_decision(self, key: str, path: str, decision: str | None) -> None:
        with self._lock:
            data = self.decisions()
            if decision:
                data.setdefault(key, {})[path] = decision
            else:
                data.get(key, {}).pop(path, None)
                if key in data and not data[key]:
                    del data[key]
            write_json(self._file("decisions.json"), data)

    # --- motivos de fallo ------------------------------------------------------------------

    def failures(self) -> dict[str, list[str]]:
        raw = read_json(self._file("failures.json"), {})
        return raw if isinstance(raw, dict) else {}

    def save_failures(self, failures: dict[str, list[str]]) -> None:
        with self._lock:
            write_json(self._file("failures.json"), failures)

    # --- última descarga -------------------------------------------------------------------

    def last_batch(self) -> Batch | None:
        raw = read_json(self._file("last_batch.json"), None)
        if raw is None:
            return None
        try:
            return Batch.model_validate(raw)
        except ValidationError:
            return None

    def save_batch(self, batch: Batch) -> None:
        with self._lock:
            write_json(self._file("last_batch.json"), batch.model_dump(mode="json"))
