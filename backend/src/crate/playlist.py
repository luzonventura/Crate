"""Lectura de playlists exportadas de Spotify con Exportify (exportify.net) y limpieza de títulos.

De cada fila se saca el título «limpio» (sin «Original Mix», «feat.», «Radio Edit»…), el remix
si lo hay («Fisher Remix») y la versión de Spotify cuando no es la original («Radio Edit»,
«Club Mix»), que es lo que hace falta para buscar en Soulseek y para nombrar el archivo.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

from pydantic import BaseModel

RE_DASH_SUFFIX = re.compile(r"\s+-\s+(.+)$")
RE_PARENS = re.compile(r"\s*[\(\[]([^\)\]]*)[\)\]]")
RE_FEAT = re.compile(r"^(feat\.?|ft\.?|featuring|with)\s", re.I)
RE_DISPOSABLE = re.compile(
    r"^(original( mix)?|radio( edit| mix)?|extended( mix| version)?|club mix|"
    r"(\d{4} )?remaster(ed)?( \d{4})?( version)?|mixed|edit|single version|album version)$",
    re.I,
)
RE_REMIX = re.compile(r"(remix|rework|re-?edit|dub|vip|bootleg|flip|mix)\b", re.I)
# Palabras que indican que un archivo es un remix o rework de otro artista, no la original.
RE_OTHER_VERSION = re.compile(
    r"(?<![a-z])(remix|rework|bootleg|re-?edit|refix|flip)(?![a-z])", re.I
)
RE_NOT_A_VERSION = re.compile(
    r"^(original( mix)?|extended( mix)?|mixed|(\d{4} )?remaster(ed)?( \d{4})?( version)?)$", re.I
)
MAX_ARTISTS_LENGTH = 110  # que la ruta del archivo no sea eterna

REQUIRED_COLUMNS = ("Track Name", "Artist Name(s)")

# Exportify cambia los nombres de las columnas según la versión y el idioma de la página: aquí
# cada columna que se usa, con los nombres que puede traer. Se comparan sin mayúsculas.
COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "Track URI": ("URI de la canción",),
    "Track Name": ("Nombre de la canción",),
    "Artist URI(s)": ("URI(s) del artista",),
    "Artist Name(s)": ("Nombre(s) del artista",),
    "Album Name": ("Nombre del álbum",),
    "Release Date": ("Album Release Date", "Fecha de lanzamiento del álbum"),
    "Duration (ms)": ("Track Duration (ms)", "Duración de la canción (ms)"),
    "Added At": ("Añadido en",),
    "Record Label": ("Label", "Sello", "Sello discográfico"),
    "Tempo": (),
}
COLUMN_LABEL = {"Track Name": "el título", "Artist Name(s)": "los artistas"}


class PlaylistError(ValueError):
    pass


class Track(BaseModel):
    key: str  # URI de Spotify (o artista|título|remix si no la hay)
    spotify_uri: str
    display: str  # «Artistas - Nombre en Spotify»
    artist: str  # artista principal
    artists: str  # todos, separados por comas
    file_artists: str  # los que van delante del título en el nombre del archivo
    title: str  # título limpio
    remix: str  # «Fisher Remix» o ""
    spotify_version: str  # «Radio Edit», «Club Mix»… o ""
    album: str = ""
    label: str = ""
    year: str = ""
    added: str = ""
    bpm: float | None = None
    duration: int = 0  # segundos, según Spotify


def _parts(title: str) -> tuple[str, list[str]]:
    """Separa «Título - Sufijo (A) [B]» en el título y sus partes entre paréntesis o guiones."""
    text = title.strip()
    parts: list[str] = []
    if match := RE_DASH_SUFFIX.search(text):
        parts.append(match.group(1).strip())
        text = text[: match.start()].strip()
    parts += [p.strip() for p in RE_PARENS.findall(text)]
    return RE_PARENS.sub("", text).strip(), parts


def clean_title(title: str) -> tuple[str, str]:
    """Devuelve ``(título, remix)``, donde remix es p. ej. «Fisher Remix» o ""."""
    text, parts = _parts(title)
    remix = ""
    for part in parts:
        if not part or RE_FEAT.match(part) or RE_DISPOSABLE.match(part):
            continue
        if RE_REMIX.search(part) and not remix:
            remix = re.sub(r"\s*extended\s*", " ", part, flags=re.I).strip()
    text = re.sub(r"\s+(feat\.?|ft\.?)\s.*$", "", text, flags=re.I).strip()
    return text, remix


def spotify_version(title: str) -> str:
    """La versión que indica Spotify si no es un remix ni la original: «Radio Edit», «Club Mix»…"""
    _, parts = _parts(title)
    for part in parts:
        if not part or RE_FEAT.match(part) or RE_NOT_A_VERSION.match(part):
            continue
        if re.search(r"\b(edit|mix|version|dub)\b", part, re.I) and not RE_OTHER_VERSION.search(
            part
        ):
            return part
    return ""


def file_artists(artists: list[str], remix_or_version: str) -> str:
    """Todos los artistas, menos los que solo firman el remix o el edit («CASSIMM Radio Edit»)."""

    def base(name: str) -> str:
        return re.sub(r"\s*\([A-Z]{2,3}\)$", "", name).strip().lower()

    context = remix_or_version.lower()
    kept = [a for a in artists if not (context and base(a) and base(a) in context)] or artists[:1]
    while len(", ".join(kept)) > MAX_ARTISTS_LENGTH and len(kept) > 1:
        kept = kept[:-1]
    return ", ".join(kept)


def _split_artists(field: str, uris: str = "") -> list[str]:
    """Los artistas de la fila. El formato antiguo los separa con «;»; el nuevo, con comas, igual
    que sus URI: solo se parte por comas si salen tantos como URI (hay nombres con coma)."""
    if ";" in field:
        raw = field.split(";")
    else:
        count = len([u for u in uris.split(",") if u.strip()])
        parts = field.split(", ")
        raw = parts if count > 1 and len(parts) == count else [field]
    return [a.strip() for a in raw if a.strip()]


def _canonical_headers(fieldnames: list[str]) -> dict[str, str]:
    """``{columna del archivo: nombre que usa Crate}`` para las columnas que se reconocen."""
    lookup = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        for name in (canonical, *aliases):
            lookup[name.casefold()] = canonical
    return {
        name: lookup[name.strip().casefold()]
        for name in fieldnames
        if name and name.strip().casefold() in lookup
    }


def _number(value: str | None) -> float | None:
    try:
        return float(value) if value else None
    except ValueError:
        return None


def read_exportify(path: Path) -> list[Track]:
    try:
        with path.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            headers = _canonical_headers(list(reader.fieldnames or []))
            rows = [
                {headers[k]: v for k, v in raw.items() if k in headers and isinstance(v, str)}
                for raw in reader
            ]
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise PlaylistError(f"No se puede leer {path.name}: {exc}") from exc
    missing = [c for c in REQUIRED_COLUMNS if c not in headers.values()]
    if missing:
        raise PlaylistError(
            f"{path.name} no parece una exportación de Exportify: no se encuentra la columna con "
            f"{COLUMN_LABEL[missing[0]]} de cada canción."
        )
    if not rows:
        raise PlaylistError(f"{path.name} está vacío.")

    tracks: list[Track] = []
    seen: set[str] = set()
    for row in rows:
        name = (row.get("Track Name") or "").strip()
        artists_field = (row.get("Artist Name(s)") or "").strip()
        if not name or not artists_field:
            continue
        title, remix = clean_title(name)
        artists = _split_artists(artists_field, row.get("Artist URI(s)") or "")
        artist = artists[0]
        version = spotify_version(name)
        uri = (row.get("Track URI") or "").strip()
        key = uri or f"{artist.lower()}|{title.lower()}|{remix.lower()}"
        if key in seen:  # el mismo track dos veces en la playlist
            continue
        seen.add(key)
        duration = _number(row.get("Duration (ms)"))
        tracks.append(
            Track(
                key=key,
                spotify_uri=uri,
                display=f"{', '.join(artists)} - {name}",
                artist=artist,
                artists=", ".join(artists),
                file_artists=file_artists(artists, f"{remix} {version}".strip()),
                title=title,
                remix=remix,
                spotify_version=version,
                album=(row.get("Album Name") or "").strip(),
                label=(row.get("Record Label") or "").strip(),
                year=(row.get("Release Date") or "")[:4],
                added=(row.get("Added At") or "")[:10],
                bpm=_number(row.get("Tempo")),
                duration=round(duration / 1000) if duration else 0,
            )
        )
    if not tracks:
        raise PlaylistError(f"{path.name} no tiene ningún track con título y artista.")
    return tracks
