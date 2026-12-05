"""La foto de tu playlist que muestra la app: el estado de cada track y sus archivos.

Se recalcula en cada carga a partir de la playlist, el registro de descargas y tu carpeta de
música, así que refleja lo que hayas movido, borrado o añadido por tu cuenta.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from crate import library
from crate.settings import SettingsStore
from crate.store import Store

RE_MIX = re.compile(r"\(([^()]*)\)(?: \(\d+\))?$")
STATUSES = ("extended", "longer", "original", "mp3", "owned", "missing")


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def build(store: Store, settings_store: SettingsStore) -> dict[str, Any]:
    settings = settings_store.load()
    tracks = store.tracks()
    downloads = store.downloads()
    failures = store.failures()
    batch = store.last_batch()
    fresh = {item.key for item in batch.downloaded} if batch else set()

    music = settings.music_path
    music_exists = bool(music and music.is_dir())
    copies: dict[str, list[dict[str, Any]]] = {}
    if music and music_exists and tracks:
        files = library.scan(music, store.library_cache)
        copies = library.find_copies(tracks, files, store.decisions())
        copies = library.exclude_own(copies, {k: Path(d.path) for k, d in downloads.items()})

    items = []
    counts = dict.fromkeys(STATUSES, 0)
    total_bytes = 0
    for position, track in enumerate(tracks):
        d = downloads.get(track.key)
        file = Path(d.path) if d else None
        present = bool(file and file.is_file())
        found = copies.get(track.key, [])
        download = None
        if d is not None and file is not None and present:
            status = "mp3" if d.is_mp3 else d.category.value
            size = _size(file)
            total_bytes += size
            match = RE_MIX.search(file.stem)
            download = {
                "path": str(file),
                "name": file.name,
                "mix": match.group(1) if match else "",
                "quality": d.quality,
                "duration": d.file_duration,
                "size": size,
                "date": d.date,
                "source_name": d.source_name,
                "in_music_dir": bool(music and file.resolve().is_relative_to(music.resolve())),
            }
        elif library.owned(found):
            status = "owned"
        else:
            status = "missing"
        counts[status] += 1
        items.append(
            {
                **track.model_dump(),
                "position": position,
                "status": status,
                "mix": download["mix"] if download else (track.remix or track.spotify_version),
                "download": download,
                "copies": found,
                "failures": failures.get(track.key, []) if status == "missing" else [],
                "fresh": track.key in fresh and download is not None,
            }
        )

    info = store.playlist_info()
    return {
        "playlist": info.model_dump() if info else None,
        "music_dir": str(music) if music else "",
        "music_dir_exists": music_exists,
        "tracks": items,
        "counts": counts,
        "total": len(items),
        "bytes": total_bytes,
    }
