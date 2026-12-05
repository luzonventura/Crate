"""La descarga entera contra Sockseek en modo sin conexión (``--mock-files-dir``).

Los «usuarios de Soulseek» son carpetas con archivos de audio sintéticos generados con ffmpeg.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from conftest import needs_ffmpeg, write_exportify
from crate.engine import SyncEngine, SyncError, SyncOptions
from crate.naming import Category
from crate.paths import find_program
from crate.settings import SettingsStore
from crate.store import Download, Store

pytestmark = [
    needs_ffmpeg,
    pytest.mark.skipif(find_program("sockseek") is None, reason="necesita Sockseek en tools/"),
]


def tone(path: Path, seconds: int, *codec: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    source = f"sine=frequency=440:duration={seconds}"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", source, "-ac", "2", *codec, str(path)],
        check=True,
    )
    return path


@pytest.fixture
def world(
    stores: tuple[Store, SettingsStore], tmp_path: Path
) -> tuple[Store, SettingsStore, Path, Path]:
    store, settings = stores
    music = tmp_path / "music"
    music.mkdir()
    mock = tmp_path / "soulseek"
    tone(mock / "userA" / "Alpha - Song One (Extended Mix).flac", 70)
    tone(mock / "userB" / "Beta - Song Two.wav", 30)
    tone(mock / "userC" / "Gamma - Song Three.mp3", 30, "-b:a", "320k")
    tone(music / "Eps - Owned Song.mp3", 30, "-b:a", "320k")
    rows = [
        ("u1", "Song One - Original Mix", "Alpha"),
        ("u2", "Song Two", "Beta"),
        ("u3", "Song Three", "Gamma"),
        ("u4", "Nowhere To Be Found", "Delta"),
        ("u5", "Owned Song", "Eps"),
    ]
    csv_path = write_exportify(
        tmp_path / "Mi Playlist.csv",
        [{"Track URI": u, "Track Name": n, "Artist Name(s)": a, "Duration (ms)": "30000"}
         for u, n, a in rows],
    )  # fmt: skip
    store.import_playlist(csv_path)
    settings.update({"music_dir": str(music)})
    return store, settings, music, mock


def test_full_batch(world: tuple[Store, SettingsStore, Path, Path]) -> None:
    store, settings, music, mock = world
    engine = SyncEngine(store, settings)
    batch = engine.run(SyncOptions(mock_dir=mock))
    assert batch is not None
    assert batch.status == "done"
    assert batch.searched == 4  # el de Eps ya lo tenías

    downloads = store.downloads()
    assert downloads["u1"].category is Category.EXTENDED
    assert downloads["u1"].quality.endswith("(de FLAC)")
    assert Path(downloads["u1"].path).name == "Alpha - Song One (Extended Mix).wav"
    assert downloads["u2"].category is Category.ORIGINAL
    assert Path(downloads["u2"].path).name == "Beta - Song Two (Original Mix).wav"
    assert downloads["u3"].is_mp3
    assert Path(downloads["u3"].path).name == "Gamma - Song Three (Original Mix).mp3"
    assert all(
        Path(d.path).parent == music.resolve() or Path(d.path).parent == music
        for d in downloads.values()
    )

    assert [m.key for m in batch.missing] == ["u4"]
    assert store.failures()["u4"]
    assert not (store.root / "staging").exists()
    assert store.last_batch() == batch
    # La segunda vez no hay nada nuevo que buscar.
    again = SyncEngine(store, settings).run(SyncOptions(mock_dir=mock))
    assert again is not None and again.searched == 1


def test_check_only_downloads_nothing(world: tuple[Store, SettingsStore, Path, Path]) -> None:
    store, settings, _, _ = world
    assert SyncEngine(store, settings).run(SyncOptions(check_only=True)) is None
    assert store.downloads() == {}


def test_requires_account(world: tuple[Store, SettingsStore, Path, Path]) -> None:
    store, settings, _, _ = world
    with pytest.raises(SyncError, match="Soulseek"):
        SyncEngine(store, settings).run(SyncOptions())


def test_renames_and_forgets_missing(world: tuple[Store, SettingsStore, Path, Path]) -> None:
    store, settings, music, _ = world
    old = tone(music / "old name.wav", 30)
    store.save_downloads(
        {
            "u2": Download(category=Category.ORIGINAL, path=str(old), quality="WAV"),
            "u1": Download(category=Category.EXTENDED, path=str(music / "gone.wav"), quality="WAV"),
        }
    )
    SyncEngine(store, settings).run(SyncOptions(check_only=True))
    downloads = store.downloads()
    assert Path(downloads["u2"].path).name == "Beta - Song Two (Original Mix).wav"
    assert "u1" not in downloads  # el archivo ya no existe: se vuelve a buscar
