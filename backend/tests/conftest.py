from __future__ import annotations

import csv
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest

from crate.playlist import Track, clean_title, file_artists, spotify_version
from crate.settings import MemorySecrets, SettingsStore
from crate.store import Store

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="necesita ffmpeg y ffprobe")

EXPORTIFY_HEADER = [
    "Track URI", "Track Name", "Artist Name(s)", "Album Name", "Duration (ms)",
    "Record Label", "Release Date", "Added At", "Tempo",
]  # fmt: skip


def make_track(name: str, artists: str = "Artist", duration: int = 200, uri: str = "") -> Track:
    title, remix = clean_title(name)
    names = artists.split(";")
    version = spotify_version(name)
    return Track(
        key=uri or f"{names[0].lower()}|{title.lower()}|{remix.lower()}",
        spotify_uri=uri,
        display=f"{', '.join(names)} - {name}",
        artist=names[0],
        artists=", ".join(names),
        file_artists=file_artists(names, f"{remix} {version}".strip()),
        title=title,
        remix=remix,
        spotify_version=version,
        duration=duration,
    )


def write_exportify(path: Path, rows: list[dict[str, str]]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=EXPORTIFY_HEADER)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in EXPORTIFY_HEADER})
    return path


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    root = tmp_path / "data"
    monkeypatch.setenv("CRATE_DATA_DIR", str(root))
    yield root


@pytest.fixture
def stores(data_dir: Path) -> tuple[Store, SettingsStore]:
    return Store(data_dir), SettingsStore(data_dir, MemorySecrets())
