from __future__ import annotations

from pathlib import Path

import pytest

from conftest import write_exportify
from crate.naming import Category
from crate.playlist import PlaylistError
from crate.settings import SettingsError, SettingsStore
from crate.store import Download, Store


def test_settings_roundtrip(stores: tuple[Store, SettingsStore], tmp_path: Path) -> None:
    _, settings = stores
    music = tmp_path / "music"
    music.mkdir()
    updated = settings.update({"music_dir": str(music), "concurrent_downloads": 4})
    assert updated.music_dir == str(music.resolve())
    assert settings.load().concurrent_downloads == 4


def test_settings_validation(stores: tuple[Store, SettingsStore], data_dir: Path) -> None:
    _, settings = stores
    with pytest.raises(SettingsError, match="desconocidos"):
        settings.update({"nope": 1})
    with pytest.raises(SettingsError, match="No existe"):
        settings.update({"music_dir": "C:/no/existe/seguro"})
    with pytest.raises(SettingsError, match="concurrent_downloads"):
        settings.update({"concurrent_downloads": 99})
    (data_dir / "sub").mkdir(parents=True)
    with pytest.raises(SettingsError, match="datos de Crate"):
        settings.update({"music_dir": str(data_dir / "sub")})


def test_broken_settings_file_does_not_block(stores: tuple[Store, SettingsStore]) -> None:
    _, settings = stores
    settings.root.mkdir(parents=True, exist_ok=True)
    settings.path.write_text('{"concurrent_downloads": 999, "queue_wait_s": 60}', encoding="utf-8")
    loaded = settings.load()
    assert loaded.concurrent_downloads == 2  # el roto vuelve al valor por defecto
    assert loaded.queue_wait_s == 60


def test_password_never_in_public_view(stores: tuple[Store, SettingsStore]) -> None:
    _, settings = stores
    settings.set_password("s3cret")
    view = settings.public_view()
    assert view["has_password"] is True
    assert "s3cret" not in str(view)
    assert "s3cret" not in (settings.path.read_text() if settings.path.exists() else "")
    settings.set_password(None)
    assert settings.public_view()["has_password"] is False
    with pytest.raises(SettingsError):
        settings.set_password("a\nb")


def test_store_downloads_and_decisions(stores: tuple[Store, SettingsStore]) -> None:
    store, _ = stores
    store.save_downloads(
        {"k": Download(category=Category.EXTENDED, path="C:/x.wav", quality="WAV 16-bit 44.1 kHz")}
    )
    assert store.downloads()["k"].category is Category.EXTENDED
    store.set_decision("k", "C:/a.mp3", "same")
    assert store.decisions() == {"k": {"C:/a.mp3": "same"}}
    store.set_decision("k", "C:/a.mp3", None)
    assert store.decisions() == {}


def test_import_playlist(stores: tuple[Store, SettingsStore], tmp_path: Path) -> None:
    store, _ = stores
    csv_path = write_exportify(
        tmp_path / "Tech House.csv",
        [{"Track URI": "u1", "Track Name": "Song", "Artist Name(s)": "A"}],
    )
    info = store.import_playlist(csv_path)
    assert (info.name, info.tracks) == ("Tech House", 1)
    assert store.playlist_info() == info
    assert [t.key for t in store.tracks()] == ["u1"]
    bad = tmp_path / "bad.csv"
    bad.write_text("x\n1\n", encoding="utf-8")
    with pytest.raises(PlaylistError):
        store.import_playlist(bad)
    assert store.playlist_info() == info  # una importación fallida no pisa la anterior
