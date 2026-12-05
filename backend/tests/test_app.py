"""Capa de escritorio: puente, servidor local y descarga en segundo plano (sin ventana)."""

from __future__ import annotations

import http.client
import json
import threading
from pathlib import Path
from typing import Any

import pytest

from conftest import needs_ffmpeg, write_exportify
from crate.app.bridge import Api, is_allowed_external
from crate.app.desktop import DesktopWindow, event_script, handle_drop
from crate.app.server import LocalServer
from crate.app.sync import SyncManager
from crate.settings import MemorySecrets, SettingsStore
from crate.store import Store


class FakeWindow:
    def __init__(self, csv: str | None = None, folder: str | None = None) -> None:
        self.csv, self.folder = csv, folder
        self.events: list[dict[str, Any]] = []

    def pick_csv(self) -> str | None:
        return self.csv

    def pick_folder(self, initial: str | None) -> str | None:
        return self.folder

    def emit(self, event: dict[str, Any]) -> None:
        self.events.append(event)


@pytest.fixture
def app(tmp_path: Path) -> tuple[Api, Store, SettingsStore, SyncManager, list[str], list[Path]]:
    store = Store(tmp_path / "data")
    settings = SettingsStore(store.root, MemorySecrets())
    sync = SyncManager(store, settings)
    server = LocalServer()
    opened: list[str] = []
    revealed: list[Path] = []
    api = Api(
        store,
        settings,
        sync,
        server,
        window=FakeWindow(),
        open_url=opened.append,
        open_path=revealed.append,
        reveal_path=revealed.append,
    )
    yield api, store, settings, sync, opened, revealed
    server.close()


def ok(result: dict[str, Any]) -> Any:
    assert result["ok"], result
    return result["data"]


def test_settings_and_account(app: Any, tmp_path: Path) -> None:
    api, _, settings, *_ = app
    music = tmp_path / "music"
    music.mkdir()
    api._bind_window(FakeWindow(folder=str(music)))
    view = ok(api.choose_music_dir())
    assert view["values"]["music_dir"] == str(music.resolve())

    view = ok(api.set_account("dj", "secreto"))
    assert view["has_password"] and view["values"]["soulseek_user"] == "dj"
    assert "secreto" not in str(view)
    assert settings.password() == "secreto"
    assert ok(api.set_account("dj", None))["has_password"]  # None: no la toca
    assert not ok(api.set_account("dj", ""))["has_password"]  # "": la borra

    bad = api.update_settings({"concurrent_downloads": 99})
    assert not bad["ok"] and "concurrent_downloads" in bad["error"]
    assert not api.update_settings({"nope": 1})["ok"]


def test_import_playlist(app: Any, tmp_path: Path) -> None:
    api, store, *_ = app
    csv = write_exportify(
        tmp_path / "Tech House.csv",
        [{"Track URI": "spotify:track:" + "a" * 22, "Track Name": "One", "Artist Name(s)": "X"}],
    )
    window = FakeWindow()
    api._bind_window(window)
    assert ok(api.import_playlist()) is None  # diálogo cancelado
    assert window.events == []  # sin archivo no hay «Importando…»
    info = ok(api.import_playlist(str(csv)))
    assert info["name"] == "Tech House" and info["tracks"] == 1
    assert window.events == [{"type": "importing", "name": "Tech House"}]
    assert len(store.tracks()) == 1
    assert not api.import_playlist(str(tmp_path / "x.txt"))["ok"]


def test_files_must_be_known(app: Any, tmp_path: Path) -> None:
    api, _, settings, _, _, revealed = app
    music = tmp_path / "music"
    music.mkdir()
    settings.update({"music_dir": str(music)})
    song = music / "A - B.mp3"
    song.write_bytes(b"ID3")
    outside = tmp_path / "secret.mp3"
    outside.write_bytes(b"ID3")

    url = ok(api.audio_url(str(song)))
    assert url.startswith("http://localhost:") and url.endswith(".mp3")
    assert str(song) not in url
    ok(api.reveal(str(song)))
    assert revealed == [song]

    for path in (str(outside), "relative.mp3", str(music / "missing.mp3"), 5):
        assert not api.audio_url(path)["ok"]
        assert not api.reveal(path)["ok"]
        assert not api.recycle(path)["ok"]
    aiff = music / "A - C.aiff"
    aiff.write_bytes(b"FORM")
    assert "no se pueden escuchar" in api.audio_url(str(aiff))["error"]


def test_external_links(app: Any) -> None:
    api, _, _, _, opened, _ = app
    assert is_allowed_external("https://open.spotify.com/track/x")
    assert not is_allowed_external("http://open.spotify.com/track/x")
    assert not is_allowed_external("https://evil.example/")
    assert not is_allowed_external("https://user@open.spotify.com/")
    assert not api.open_external("https://evil.example/")["ok"]
    ok(api.open_external("https://www.slsknet.org/"))
    assert opened == ["https://www.slsknet.org/"]


def test_start_sync_reports_what_is_missing(app: Any) -> None:
    api, *_ = app
    result = api.start_sync({})
    assert not result["ok"] and "carpeta de música" in result["error"]
    assert not api.start_sync({"limit": 0})["ok"]
    assert not api.start_sync({"limit": True})["ok"]
    assert not api.start_sync({"check_only": "yes"})["ok"]
    assert ok(api.sync_status())["progress"]["running"] is False


def test_api_hides_internals(app: Any) -> None:
    api, *_ = app
    public = [name for name in vars(api) if not name.startswith("_")]
    assert public == []


@needs_ffmpeg
def test_check_only_sync_emits_events(app: Any, tmp_path: Path) -> None:
    api, _, settings, sync, *_ = app
    music = tmp_path / "music"
    music.mkdir()
    settings.update({"music_dir": str(music)})
    csv = write_exportify(
        tmp_path / "p.csv", [{"Track URI": "u1", "Track Name": "One", "Artist Name(s)": "X"}]
    )
    ok(api.import_playlist(str(csv)))

    events: list[dict[str, Any]] = []
    done = threading.Event()

    def listen(event: dict[str, Any]) -> None:
        events.append(event)
        if event["type"] == "sync_finished":
            done.set()

    sync.subscribe(listen)
    ok(api.start_sync({"check_only": True}))
    assert done.wait(20)
    finished = events[-1]
    assert finished == {"type": "sync_finished", "batch": None, "error": None, "check_only": True}
    lines = [line for e in events if e["type"] == "sync" for line in e["lines"]]
    assert any("Por buscar: 1" in line for line in lines)
    assert ok(api.sync_status())["progress"]["running"] is False


def test_server_serves_only_registered_files(tmp_path: Path) -> None:
    song = tmp_path / "a.wav"
    song.write_bytes(bytes(range(256)) * 4)
    server = LocalServer()
    try:
        url = server.register(song)
        path = url.split(str(server.port), 1)[1]

        def get(target: str, headers: dict[str, str] | None = None) -> http.client.HTTPResponse:
            conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
            conn.request(
                "GET", target, headers={"Host": f"localhost:{server.port}", **(headers or {})}
            )
            return conn.getresponse()

        whole = get(path)
        assert whole.status == 200 and whole.read() == song.read_bytes()
        part = get(path, {"Range": "bytes=10-19"})
        assert part.status == 206 and part.read() == song.read_bytes()[10:20]
        assert get("/media/" + "x" * 22 + ".wav").status == 404
        assert get("/../a.wav").status == 404  # sin interfaz registrada, nada estático
        evil = get(path, {"Host": "evil.example"})
        assert evil.status == 403
    finally:
        server.close()


def test_events_are_safe_javascript() -> None:
    event = {"type": "x", "title": "</script><b>'\"`${x}  Ñ"}
    script = event_script(event)
    assert script.startswith('window.dispatchEvent(new CustomEvent("crate:event", {detail: ')
    payload = script.removeprefix(
        'window.dispatchEvent(new CustomEvent("crate:event", {detail: '
    ).removesuffix("}))")
    assert payload.isascii()  # sin separadores de línea Unicode que rompan el literal
    assert json.loads(payload) == event


def test_drop_imports_playlist(app: Any, tmp_path: Path) -> None:
    api, store, *_ = app
    csv = write_exportify(
        tmp_path / "Drop.csv", [{"Track URI": "u1", "Track Name": "One", "Artist Name(s)": "X"}]
    )

    class Ctx:
        pass

    ctx: Any = Ctx()
    ctx.api = api
    emitted: list[dict[str, Any]] = []
    handle_drop({"dataTransfer": {"files": [{"pywebviewFullPath": str(csv)}]}}, ctx, emitted.append)
    assert emitted[-1]["type"] == "playlist_imported"
    handle_drop({"dataTransfer": {"files": []}}, ctx, emitted.append)
    assert emitted[-1]["type"] == "error"
    assert store.playlist_info() is not None


def test_desktop_window_dialogs() -> None:
    class Native:
        def __init__(self) -> None:
            self.scripts: list[str] = []

        def create_file_dialog(self, kind: int, **kwargs: Any) -> Any:
            return ("C:/a.csv",) if kind == 1 else "C:/Music"

        def run_js(self, script: str) -> None:
            self.scripts.append(script)

    native = Native()
    window = DesktopWindow(native, 1, 2)
    assert window.pick_csv() == "C:/a.csv"
    assert window.pick_folder(None) == "C:/Music"
    window.emit({"type": "x"})
    assert native.scripts
