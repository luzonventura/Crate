"""Cómo se busca cada track en Soulseek y cómo se llama el archivo que se guarda.

Nombres: ``Artistas - Título (Versión).wav``, por ejemplo
``John Summit, Hayla - Where You Are (Extended Mix).wav`` o
``Fisher - Losing It (Club Mix).mp3``.
"""

from __future__ import annotations

import re
from enum import StrEnum

from crate.playlist import Track

RE_FILE_MIX = re.compile(r"[\(\[]([^\(\)\[\]]*\b(?:mix|version|dub)\b[^\(\)\[\]]*)[\)\]]", re.I)
RE_UNSAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


class Category(StrEnum):
    """Qué versión se consiguió."""

    EXTENDED = "extended"  # se llama Extended
    LONGER = "longer"  # dura más que la de Spotify sin decir Extended
    ORIGINAL = "original"  # la misma versión que en Spotify


class SearchMode(StrEnum):
    """Las cuatro pasadas de búsqueda."""

    BY_NAME = "by_name"  # «Título (Extended Mix)»
    BY_LENGTH = "by_length"  # cualquier versión más larga que la de Spotify
    ORIGINAL = "original"  # la versión de Spotify
    MP3 = "mp3"  # lo que no existe sin pérdida, en MP3 320


def mix_label(track: Track, extended: bool) -> str:
    if track.remix:
        if extended:
            return re.sub(r"(\w+)$", r"Extended \1", track.remix, count=1)
        return track.remix
    return "Extended Mix" if extended else "Original Mix"


def search_title(track: Track, mode: SearchMode) -> str:
    if mode is SearchMode.BY_NAME:
        return f"{track.title} ({mix_label(track, extended=True)})"
    return f"{track.title} ({track.remix})" if track.remix else track.title


def search_artist(artist: str) -> str:
    # «Marian (BR)» -> «Marian»: Soulseek exige todas las palabras y casi ningún archivo trae
    # el país.
    return re.sub(r"\s*\([^)]*\)", "", artist).strip() or artist


def mix_from_filename(stem: str) -> str:
    """La versión que dice el nombre del archivo de Soulseek, p. ej. «Club Mix»."""
    found = RE_FILE_MIX.findall(stem.replace("_", " "))
    return found[-1].strip().title() if found else ""


def safe_filename(text: str) -> str:
    text = RE_UNSAFE.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip().rstrip(".")


def final_name(track: Track, category: Category, source_stem: str = "") -> str:
    """Nombre del archivo (sin extensión)."""
    if category is Category.EXTENDED:
        mix = mix_label(track, extended=True)
    elif category is Category.LONGER and not track.remix:
        # Más larga que la de Spotify sin llamarse Extended: el nombre de la versión si el
        # archivo lo trae (Club Mix, Dub Mix…); si no, Original Mix.
        mix = mix_from_filename(source_stem) or "Original Mix"
    elif category is Category.ORIGINAL and not track.remix and track.spotify_version:
        # Es la misma versión que la de Spotify: se llama como allí (Radio Edit, Club Mix…).
        mix = track.spotify_version
    else:
        mix = mix_label(track, extended=False)
    return safe_filename(f"{track.file_artists or track.artist} - {track.title} ({mix})")


def strip_copy_suffix(stem: str) -> str:
    """«Nombre (2)» cuenta como el mismo nombre que «Nombre»."""
    return re.sub(r" \(\d+\)$", "", stem)
