"""Todo lo que tiene que ver con Sockseek (github.com/fiso64/sockseek), el cliente de Soulseek.

Crate le pasa un CSV con lo que hay que buscar en cada pasada y lee su salida línea a línea
para mostrar el progreso en directo y saber por qué falló cada track.
"""

from __future__ import annotations

import csv
import re
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from crate.naming import SearchMode, search_artist, search_title
from crate.playlist import Track
from crate.settings import Settings

REASONS = {
    "No search results": "No hay ningún WAV, FLAC ni AIFF con ese título.",
    "All downloads failed": "Lo hay, pero nadie lo sirvió (cola llena o usuario desconectado).",
}
MP3_NOT_FOUND = "Tampoco hay MP3 de 320 kbps: no se encuentra o solo está en baja calidad."

_LINE = re.compile(
    r"SongJob: (?P<event>searching|downloading|succeeded|failed)(?: \[(?P<reason>[^\]]+)\])?: "
    r"(?P<rest>.+)$"
)


@dataclass(frozen=True)
class SongEvent:
    event: str  # searching | downloading | succeeded | failed
    name: str  # «Artista - Título» tal como se buscó
    reason: str | None = None


def parse_line(line: str) -> SongEvent | None:
    match = _LINE.search(line)
    if not match:
        return None
    event, rest = match.group("event"), match.group("rest").strip()
    if event in ("downloading", "succeeded") and ": " in rest:
        rest = rest.rsplit(": ", 1)[0]  # quita la ruta del archivo en Soulseek
    return SongEvent(event, rest, match.group("reason"))


def search_name(track: Track, mode: SearchMode) -> str:
    """Cómo aparece el track en la salida de Sockseek («Artista - Título»)."""
    return f"{search_artist(track.artist)} - {search_title(track, mode)}"


def longer_target(track: Track, settings: Settings) -> int:
    """Duración que se pide en la pasada «más larga»: con la tolerancia, solo entran archivos
    que duran entre Spotify + extra y Spotify + extra + 2 × ventana."""
    return track.duration + settings.longer_extra_s + settings.longer_window_s


def write_search_csv(path: Path, tracks: list[Track], mode: SearchMode, settings: Settings) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        if mode is SearchMode.BY_NAME:
            # Sin duración: la Extended dura más y Sockseek preferiría la corta.
            writer.writerow(["Artist", "Title", "Album"])
            for t in tracks:
                writer.writerow([search_artist(t.artist), search_title(t, mode), t.album])
            return
        writer.writerow(["Artist", "Title", "Album", "Length"])
        for t in tracks:
            if mode is SearchMode.BY_LENGTH:
                length: int | str = longer_target(t, settings)
            else:
                length = t.duration or ""
            writer.writerow([search_artist(t.artist), search_title(t, mode), t.album, length])


def build_command(
    sockseek: Path,
    search_csv: Path,
    staging: Path,
    mode: SearchMode,
    settings: Settings,
    log_file: Path,
    *,
    config: Path | None,
    mock_dir: Path | None = None,
) -> list[str]:
    command = [
        str(sockseek),
        str(search_csv),
        "-o",
        str(staging),
        "--name-format",
        "{snum}/{slsk-filename}",
        "--artist-col",
        "Artist",
        "--title-col",
        "Title",
        "--album-col",
        "Album",
        # El nombre del archivo tiene que contener el título: evita que baje otro track de
        # la misma carpeta o EP cuando falla la descarga buena.
        "--strict-title",
        "--pref-strict-artist",
        *(
            ["--format", "mp3", "--pref-format", "mp3", "--min-bitrate", "320"]
            if mode is SearchMode.MP3
            else ["--format", "wav,aiff,aif,flac", "--pref-format", "wav"]
        ),
        "--pref-max-bitrate",
        "99999",
        "--pref-max-samplerate",
        "192000",
        "--no-write-index",
        "--no-skip-existing",
        "--no-progress",
        # Pocas descargas a la vez: con muchas, quien comparte mucho rechaza con «Too many
        # files» por superar su límite de cola por persona.
        "--concurrent-jobs",
        str(settings.concurrent_downloads),
        # Muchos usuarios te ponen en cola; con poca espera se abandonan descargas que
        # habrían empezado.
        "--max-stale-time",
        str(settings.queue_wait_s * 1000),
        "--log-file",
        str(log_file),
    ]
    if mode is not SearchMode.BY_NAME:
        command += ["--length-col", "Length"]
    if mode is SearchMode.BY_NAME:
        command += ["--fallback-level", "1"]
    elif mode is SearchMode.BY_LENGTH:
        command += ["--fallback-level", "1", "--length-tol", str(settings.longer_window_s)]
    if mock_dir is not None:
        command += ["--no-config", "--mock-files-dir", str(mock_dir)]
    elif config is not None:
        command += ["--config", str(config)]
    return command


@contextmanager
def credentials_file(user: str, password: str) -> Iterator[Path]:
    """Un ``sockseek.conf`` temporal con tu cuenta, que se borra al salir del bloque."""
    if not user or not password or any(c in user + password for c in "\r\n"):
        raise ValueError("Usuario o contraseña de Soulseek no válidos.")
    folder = Path(tempfile.mkdtemp(prefix="crate-"))
    try:
        config = folder / "sockseek.conf"
        config.write_text(f"username = {user}\npassword = {password}\n", encoding="utf-8")
        yield config
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def failure_reasons(log_text: str) -> dict[str, str]:
    """``{«Artista - Título» en minúsculas: motivo}`` a partir del registro de Sockseek."""
    reasons = {}
    for match in re.finditer(r"failed \[([^\]]+)\]: (.+)", log_text):
        reasons[match.group(2).strip().lower()] = match.group(1)
    return reasons


def explain(reason: str, mode: SearchMode) -> str:
    if mode is SearchMode.MP3 and reason == "No search results":
        return MP3_NOT_FOUND
    return REASONS.get(reason, reason)
