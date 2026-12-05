"""Qué tracks de la playlist ya tienes en tu carpeta de música.

Compara el nombre de cada archivo y sus etiquetas (artista y título) con cada track:

* **segura**: coincide el título y al menos un artista. Ese track no se busca.
* **posible**: coincide el título, pero el archivo no dice el artista. Lo decides tú en la app.
* **confirmada**: una posible que confirmaste. Las que descartaste no vuelven a salir.

Las etiquetas se leen con ffprobe una sola vez y se guardan en caché (por ruta, fecha de
modificación y tamaño).
"""

from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any

from crate import proc
from crate.paths import require_program
from crate.playlist import Track
from crate.store import write_json

AUDIO_EXTENSIONS = frozenset(
    {".mp3", ".wav", ".flac", ".aif", ".aiff", ".m4a", ".ogg", ".opus", ".alac", ".wma"}
)
# Palabras que no sirven para identificar un título.
STOPWORDS = frozenset(
    {
        "the", "a", "an", "el", "la", "los", "las", "original", "mix", "extended", "radio",
        "edit", "version", "feat", "ft", "featuring", "with", "and", "y", "x", "vs",
        "remaster", "remastered",
    }
)  # fmt: skip
RE_WEBSITE = re.compile(r"(www\.)?[a-z0-9-]+\.(com|org|net|ru|info|club|to|me)\b")
# Sin «edit»: «Radio Edit» es la misma canción.
RE_OTHER_VERSION = re.compile(r"\b(remix|rework|bootleg|refix|flip|vip)\b")
REMIX_WORDS = frozenset({"remix", "rework", "bootleg", "refix", "flip", "vip", "dub"})
# Máximo de palabras «sobrantes» para proponer como posible un archivo sin artista: evita
# que «White» case con «White Tee (… Edit) [FREE DL]».
MAX_EXTRA_WORDS = 3


class MatchLevel(StrEnum):
    CONFIRMED = "confirmed"
    SURE = "sure"
    POSSIBLE = "possible"


class Decision(StrEnum):
    SAME = "same"  # «Sí, es la misma»
    DIFFERENT = "different"  # «No es esta»


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).lower().replace("_", " ")
    return RE_WEBSITE.sub(" ", text)


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", normalize(text)))


def keywords(text: str) -> set[str]:
    return words(text) - STOPWORDS


def artist_words(name: str) -> set[str]:
    # «VITO (UK)» -> {"vito"}: el país entre paréntesis casi nunca viene en el archivo.
    return keywords(re.sub(r"\(.*?\)", " ", name))


@dataclass
class LibraryFile:
    path: Path
    relative: str
    ext: str
    artist_tag: str
    title_tag: str
    duration: int
    kbps: int
    size: int
    words: set[str] = field(repr=False)
    artist_known: bool = field(repr=False)

    def as_copy(self, level: MatchLevel) -> dict[str, Any]:
        return {
            "path": str(self.path),
            "name": self.path.name,
            "relative": self.relative,
            "ext": self.ext,
            "duration": self.duration,
            "kbps": self.kbps,
            "size": self.size,
            "level": level.value,
        }


def _probe_tags(path: Path) -> dict[str, Any]:
    result = proc.run(
        [
            require_program("ffprobe"),
            "-v",
            "error",
            "-show_entries",
            "format=duration,bit_rate:format_tags=artist,title,album_artist",
            "-of",
            "json",
            path,
        ],
        timeout=60,
    )
    try:
        fmt = json.loads(result.stdout or "{}").get("format", {})
    except json.JSONDecodeError:
        fmt = {}
    tags = {k.lower(): v for k, v in (fmt.get("tags") or {}).items()}
    return {
        "artist_tag": tags.get("artist") or tags.get("album_artist") or "",
        "title_tag": tags.get("title") or "",
        "duration": round(float(fmt.get("duration") or 0)),
        "kbps": round(int(fmt.get("bit_rate") or 0) / 1000),
    }


def scan(folder: Path, cache_path: Path) -> list[LibraryFile]:
    """Los archivos de audio de ``folder`` (subcarpetas incluidas) con sus etiquetas."""
    if not folder.is_dir():
        return []
    try:
        cache: dict[str, dict[str, Any]] = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    fresh: dict[str, dict[str, Any]] = {}
    files: list[LibraryFile] = []
    for root, _dirs, names in os.walk(folder):
        for name in names:
            path = Path(root) / name
            if path.suffix.lower() not in AUDIO_EXTENSIONS:
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            key = str(path)
            entry = cache.get(key)
            if (
                not entry
                or entry.get("mtime") != stat.st_mtime
                or entry.get("size") != stat.st_size
            ):
                entry = {**_probe_tags(path), "mtime": stat.st_mtime, "size": stat.st_size}
            fresh[key] = entry
            files.append(
                LibraryFile(
                    path=path,
                    relative=str(path.relative_to(folder)),
                    ext=path.suffix.lower().lstrip("."),
                    artist_tag=entry["artist_tag"],
                    title_tag=entry["title_tag"],
                    duration=entry["duration"],
                    kbps=entry["kbps"],
                    size=entry["size"],
                    words=words(f"{path.stem} {entry['artist_tag']} {entry['title_tag']}"),
                    artist_known=bool(entry["artist_tag"]) or " - " in path.stem,
                )
            )
    if fresh != cache:
        write_json(cache_path, fresh)  # atómico: la app y una descarga pueden escanear a la vez
    return files


def find_copies(
    tracks: Iterable[Track],
    files: list[LibraryFile],
    decisions: dict[str, dict[str, str]],
) -> dict[str, list[dict[str, Any]]]:
    """``{clave: [coincidencias]}`` ordenadas de más a menos segura."""
    index: dict[str, list[int]] = {}
    for i, f in enumerate(files):
        for w in f.words:
            index.setdefault(w, []).append(i)

    order = {MatchLevel.CONFIRMED: 0, MatchLevel.SURE: 1, MatchLevel.POSSIBLE: 2}
    result: dict[str, list[dict[str, Any]]] = {}
    for track in tracks:
        title = keywords(track.title)
        if not title:
            continue
        # Candidatos: los archivos que contienen la palabra del título menos común.
        rarest = min(title, key=lambda w: len(index.get(w, [])))
        artists = [a for a in (artist_words(n) for n in track.artists.split(",")) if a]
        remixer = keywords(track.remix) - REMIX_WORDS if track.remix else set()
        chosen = decisions.get(track.key, {})

        found: list[tuple[MatchLevel, LibraryFile]] = []
        for i in index.get(rarest, []):
            f = files[i]
            if not title <= f.words:
                continue
            if remixer and not remixer <= f.words:
                continue  # buscas un remix concreto y este archivo no es de ese remixer
            if not remixer:
                leftover = f.words - title - set().union(*artists)
                if any(RE_OTHER_VERSION.fullmatch(w) for w in leftover):
                    continue  # el archivo es un remix y tú buscas la original
            decision = chosen.get(str(f.path))
            if decision == Decision.DIFFERENT:
                continue
            if decision == Decision.SAME:
                level = MatchLevel.CONFIRMED
            elif any(a <= f.words for a in artists):
                level = MatchLevel.SURE
            elif (
                not f.artist_known and len(f.words - STOPWORDS - title - remixer) <= MAX_EXTRA_WORDS
            ):
                level = MatchLevel.POSSIBLE
            else:
                continue
            found.append((level, f))
        if found:
            found.sort(key=lambda item: order[item[0]])
            result[track.key] = [f.as_copy(level) for level, f in found]
    return result


def same_file(a: Path | str, b: Path | str) -> bool:
    return os.path.normcase(str(Path(a).resolve())) == os.path.normcase(str(Path(b).resolve()))


def exclude_own(
    copies: dict[str, list[dict[str, Any]]], own: dict[str, Path]
) -> dict[str, list[dict[str, Any]]]:
    """Quita de las copias de cada track su propia descarga: no es una copia de sí misma."""
    result = {}
    for key, found in copies.items():
        mine = own.get(key)
        kept = [c for c in found if not (mine and same_file(c["path"], mine))]
        if kept:
            result[key] = kept
    return result


def owned(copies: list[dict[str, Any]]) -> bool:
    """Si alguna coincidencia es segura o confirmada (el track ya es tuyo)."""
    return any(c["level"] in (MatchLevel.SURE, MatchLevel.CONFIRMED) for c in copies)


def send_to_recycle_bin(path: Path) -> bool:
    """Envía un archivo a la Papelera de reciclaje de Windows (se puede recuperar)."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [
            ("hwnd", wintypes.HWND),
            ("wFunc", wintypes.UINT),
            ("pFrom", wintypes.LPCWSTR),
            ("pTo", wintypes.LPCWSTR),
            ("fFlags", ctypes.c_ushort),
            ("fAnyOperationsAborted", wintypes.BOOL),
            ("hNameMappings", ctypes.c_void_p),
            ("lpszProgressTitle", wintypes.LPCWSTR),
        ]

    fo_delete = 3
    flags = 0x4 | 0x10 | 0x40 | 0x400  # silencioso, sin confirmar, deshacer, sin errores
    op = SHFILEOPSTRUCTW(None, fo_delete, f"{path}\0", None, flags, False, None, None)
    shell32: Any = ctypes.windll.shell32
    return bool(shell32.SHFileOperationW(ctypes.byref(op)) == 0 and not path.exists())
