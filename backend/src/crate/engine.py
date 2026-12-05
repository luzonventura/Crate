"""El motor: compara la playlist con tu carpeta y descarga lo que falta, en cuatro pasadas.

1. **Extended**: busca «Título (Extended Mix)» o «Título (X Extended Remix)» por su nombre.
2. **Más larga**: cualquier versión que dure al menos ``longer_extra_s`` más que la de Spotify
   (una Extended que no lo dice, o la Original Mix cuando en Spotify está el Radio Edit).
3. **Original**: la misma versión que en Spotify.
4. **MP3 320**: lo que no existe en WAV, FLAC ni AIFF (si está activado).

Todo se guarda en WAV: FLAC y AIFF se convierten sin pérdida. Los MP3 se guardan tal cual.
Antes de buscar se descarta lo que ya tienes (ver ``crate.library``) y lo que ya descargó
Crate y sigue en su sitio.
"""

from __future__ import annotations

import re
import shutil
import threading
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from crate import audio, library, proc, soulseek
from crate.naming import Category, SearchMode, final_name, strip_copy_suffix
from crate.paths import require_program
from crate.playlist import RE_OTHER_VERSION, Track
from crate.settings import Settings, SettingsStore
from crate.store import Batch, BatchItem, Download, Store, now

PASSES: tuple[tuple[SearchMode, str, str], ...] = (
    (SearchMode.BY_NAME, "Extended", "La versión Extended, buscada por su nombre"),
    (SearchMode.BY_LENGTH, "Más larga", "Cualquier versión más larga que la de Spotify"),
    (SearchMode.ORIGINAL, "Original", "La misma versión que en Spotify"),
    (SearchMode.MP3, "MP3 320", "Lo que no existe sin pérdida, en MP3 de 320 kbps"),
)
PASS_LABEL = {mode: label for mode, label, _ in PASSES}
MIN_MP3_KBPS = 315  # muchos clientes no anuncian el bitrate: se comprueba ya descargado
LOG_LINES = 400


class SyncError(RuntimeError):
    """Algo impide empezar (falta la carpeta, la cuenta, Sockseek…)."""


@dataclass
class SyncOptions:
    limit: int | None = None  # solo los N primeros (o últimos) tracks de la playlist
    from_end: bool = False  # empezar por lo último que añadiste
    check_only: bool = False  # solo revisar tu carpeta, sin descargar
    mock_dir: Path | None = None  # pruebas sin conexión (archivos locales como Soulseek)


@dataclass
class PassState:
    mode: SearchMode
    label: str
    detail: str
    status: str = "pending"  # pending | running | done | skipped
    total: int = 0
    done: int = 0  # tracks ya resueltos en esta pasada (conseguidos o fallidos)
    found: int = 0


@dataclass
class Progress:
    """Estado en directo de una descarga, tal como lo ve la interfaz."""

    running: bool = False
    phase: str = "idle"  # preparing | scanning | searching | finishing | idle
    message: str = ""
    check_only: bool = False
    started: str | None = None
    searched: int = 0  # tracks que se buscan en esta descarga
    downloaded: int = 0
    current: str | None = None  # «Artista - Título» que se está buscando o bajando
    current_state: str | None = None  # searching | downloading
    passes: list[PassState] = field(default_factory=list)
    log: deque[str] = field(default_factory=lambda: deque(maxlen=LOG_LINES))

    def snapshot(self) -> dict[str, Any]:
        return {
            "running": self.running,
            "phase": self.phase,
            "message": self.message,
            "check_only": self.check_only,
            "started": self.started,
            "searched": self.searched,
            "downloaded": self.downloaded,
            "current": self.current,
            "current_state": self.current_state,
            "passes": [
                {
                    "mode": p.mode.value,
                    "label": p.label,
                    "detail": p.detail,
                    "status": p.status,
                    "total": p.total,
                    "done": p.done,
                    "found": p.found,
                }
                for p in self.passes
            ],
        }


OnChange = Callable[[Progress], None]


def unique_path(folder: Path, base: str, suffix: str) -> Path:
    target = folder / f"{base}{suffix}"
    n = 2
    while target.exists():
        target = folder / f"{base} ({n}){suffix}"
        n += 1
    return target


class SyncEngine:
    def __init__(
        self,
        store: Store,
        settings_store: SettingsStore,
        on_change: OnChange | None = None,
        cancel: threading.Event | None = None,
        on_log: Callable[[str], None] | None = None,
    ) -> None:
        self.store = store
        self.settings_store = settings_store
        self.progress = Progress()
        self._on_change = on_change or (lambda _p: None)
        self._on_log = on_log or (lambda _line: None)
        self._cancel = cancel or threading.Event()
        self._process: Any = None

    # --- comunicación con la interfaz ----------------------------------------------------------

    def _changed(self) -> None:
        self._on_change(self.progress)

    def _log(self, line: str) -> None:
        self.progress.log.append(line)
        self._on_log(line)

    def _phase(self, phase: str, message: str) -> None:
        self.progress.phase = phase
        self.progress.message = message
        self._log(message)
        self._changed()

    def stop(self) -> None:
        """Para la descarga: lo ya descargado se queda; lo demás se busca la próxima vez."""
        self._cancel.set()
        if self._process is not None:
            proc.kill_tree(self._process)

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def check_ready(self, options: SyncOptions) -> None:
        """Lanza ``SyncError`` (o ``MissingProgramError``) si falta algo para empezar."""
        self._check_ready(self.settings_store.load(), options)

    # --- la descarga -----------------------------------------------------------------------

    def run(self, options: SyncOptions) -> Batch | None:
        settings = self.settings_store.load()
        music = self._check_ready(settings, options)
        tracks = self.store.tracks()
        if options.limit:
            tracks = tracks[-options.limit :] if options.from_end else tracks[: options.limit]

        p = self.progress
        p.running, p.check_only, p.started = True, options.check_only, now()
        p.passes = [PassState(mode, label, detail) for mode, label, detail in PASSES]
        self._phase("preparing", f"Playlist: {len(tracks)} tracks.")

        downloads = self._existing_downloads()
        self._rename_downloads(tracks, downloads)
        self.store.save_downloads(downloads)

        self._phase("scanning", f"Revisando tu carpeta de música: {music}")
        files = library.scan(music, self.store.library_cache)
        copies = library.find_copies(tracks, files, self.store.decisions())
        copies = library.exclude_own(copies, {k: Path(d.path) for k, d in downloads.items()})
        owned = {k for k, found in copies.items() if library.owned(found)}
        retry_mp3 = (
            {k for k, d in downloads.items() if d.is_mp3} if settings.retry_mp3_as_wav else set()
        )
        pending = [
            t
            for t in tracks
            if t.key not in owned and (t.key not in downloads or t.key in retry_mp3)
        ]
        if options.from_end:
            pending.reverse()  # solo cambia el orden de búsqueda
        have = sum(1 for t in tracks if t.key in downloads or t.key in owned)
        self._phase(
            "scanning",
            f"Ya tienes {have} de {len(tracks)}. Por buscar: {len(pending)}.",
        )
        if options.check_only:
            p.running, p.phase = False, "idle"
            self._phase("idle", "Revisión hecha. No se ha descargado nada.")
            return None
        return self._download(pending, downloads, settings, music, options)

    def _check_ready(self, settings: Settings, options: SyncOptions) -> Path:
        music = settings.music_path
        if music is None:
            raise SyncError("Primero elige tu carpeta de música en Ajustes.")
        if not music.is_dir():
            raise SyncError(f"No encuentro tu carpeta de música ({music}). Elígela en Ajustes.")
        if not self.store.playlist_csv.is_file():
            raise SyncError("Primero importa tu playlist (la exportación de Exportify).")
        require_program("ffprobe")
        if not options.check_only:
            require_program("sockseek")
            require_program("ffmpeg")
            if options.mock_dir is None and not (
                settings.soulseek_user and self.settings_store.password()
            ):
                raise SyncError("Falta tu cuenta de Soulseek: ponla en Ajustes.")
        return music

    def _existing_downloads(self) -> dict[str, Download]:
        """Lo descargado que sigue en su sitio. Si borras un archivo, se vuelve a buscar."""
        downloads = self.store.downloads()
        return {k: d for k, d in downloads.items() if Path(d.path).is_file()}

    def _rename_downloads(self, tracks: list[Track], downloads: dict[str, Download]) -> None:
        """Pone a lo ya descargado el nombre que le daría hoy Crate (artistas, versión)."""
        by_key = {t.key: t for t in tracks}
        renamed = 0
        for key, d in downloads.items():
            track = by_key.get(key)
            current = Path(d.path)
            if track is None:
                continue
            base = final_name(track, d.category, Path(d.source_name).stem)
            if strip_copy_suffix(current.stem) == base:
                continue
            target = unique_path(current.parent, base, current.suffix)
            try:
                current.rename(target)
            except OSError:
                continue
            d.path = str(target)
            self._log(f"Renombrado: {current.name} → {target.name}")
            renamed += 1
        if renamed:
            self._log(f"Nombres corregidos: {renamed}")

    # --- descarga --------------------------------------------------------------------------

    def _download(
        self,
        pending: list[Track],
        downloads: dict[str, Download],
        settings: Settings,
        music: Path,
        options: SyncOptions,
    ) -> Batch:
        p = self.progress
        p.searched = len(pending)
        previous = dict(downloads)
        found: dict[str, Download] = {}
        attempts: dict[str, list[str]] = {}
        batch = Batch(started=now(), status="running", searched=len(pending))
        self.store.save_batch(batch)
        staging_root = self.store.root / "staging"
        finished = False
        try:
            for state in p.passes:
                mode = state.mode
                if mode is SearchMode.MP3 and not settings.mp3_fallback:
                    state.status = "skipped"
                    continue
                todo = [
                    t
                    for t in pending
                    if t.key not in found
                    and (mode is not SearchMode.BY_LENGTH or t.duration)
                    and not (mode is SearchMode.MP3 and t.key in downloads)  # ya tiene su MP3
                ]
                if not todo:
                    state.status = "skipped"
                    continue
                if self.cancelled:
                    break
                state.status, state.total = "running", len(todo)
                self._phase("searching", f"Pasada {PASS_LABEL[mode]}: {len(todo)} tracks.")
                staging = staging_root / mode.value
                shutil.rmtree(staging, ignore_errors=True)
                staging.mkdir(parents=True)
                log_file = self._run_sockseek(staging, todo, mode, settings, options, state)
                results = self._collect(staging, todo, mode, music, settings, attempts)
                self._note_failures(log_file, todo, mode, results, attempts)
                self._replace_mp3(results, downloads)
                found.update(results)
                downloads.update(results)
                state.found = len(results)
                state.status = "done"
                p.downloaded = len(found)
                self.store.save_downloads(downloads)
                batch = self._summary(pending, found, previous, attempts, batch.started, "running")
                self.store.save_batch(batch)
                self._changed()
            finished = not self.cancelled
        finally:
            shutil.rmtree(staging_root, ignore_errors=True)
            failures = self.store.failures()
            for t in pending:
                if t.key in found:
                    failures.pop(t.key, None)
                elif attempts.get(t.key):
                    failures[t.key] = attempts[t.key]
            self.store.save_failures(failures)
            status = "done" if finished else "stopped"
            batch = self._summary(pending, found, previous, attempts, batch.started, status)
            self.store.save_batch(batch)
            p.running, p.current, p.current_state = False, None, None
            for state in p.passes:
                if state.status in ("pending", "running"):
                    state.status = "skipped" if state.status == "pending" else "done"
            self._phase(
                "idle",
                f"Descarga {'terminada' if finished else 'parada'}: {len(found)} descargados, "
                f"{len(pending) - len(found)} sin conseguir.",
            )
        return batch

    def _run_sockseek(
        self,
        staging: Path,
        todo: list[Track],
        mode: SearchMode,
        settings: Settings,
        options: SyncOptions,
        state: PassState,
    ) -> Path:
        search_csv = staging / "search.csv"
        soulseek.write_search_csv(search_csv, todo, mode, settings)
        logs = self.store.logs_dir
        logs.mkdir(parents=True, exist_ok=True)
        log_file = logs / f"{datetime.now():%Y%m%d-%H%M%S}-{mode.value}.log"
        by_name = {soulseek.search_name(t, mode).lower(): t for t in todo}
        resolved: set[str] = set()

        def launch(config: Path | None) -> None:
            command = soulseek.build_command(
                require_program("sockseek"),
                search_csv,
                staging,
                mode,
                settings,
                log_file,
                config=config,
                mock_dir=options.mock_dir,
            )
            self._process = proc.spawn(command, cwd=staging)
            try:
                for raw in self._process.stdout or ():
                    line = raw.rstrip()
                    if not line:
                        continue
                    self._log(line)
                    event = soulseek.parse_line(line)
                    if event is not None:
                        track = by_name.get(event.name.lower())
                        self.progress.current = track.display if track else event.name
                        if event.event in ("searching", "downloading"):
                            self.progress.current_state = event.event
                        elif track is not None and track.key not in resolved:
                            resolved.add(track.key)
                            state.done = len(resolved)
                    self._changed()
                    if self.cancelled:
                        proc.kill_tree(self._process)
                        break
                self._process.wait()
            finally:
                self._process = None

        if options.mock_dir is not None:
            launch(None)
        else:
            password = self.settings_store.password() or ""
            with soulseek.credentials_file(settings.soulseek_user, password) as config:
                launch(config)
        self.progress.current = None
        return log_file

    def _collect(
        self,
        staging: Path,
        todo: list[Track],
        mode: SearchMode,
        music: Path,
        settings: Settings,
        attempts: dict[str, list[str]],
    ) -> dict[str, Download]:
        """Valida lo que ha bajado Sockseek, lo convierte a WAV y lo deja en tu carpeta."""
        label = PASS_LABEL[mode]
        results: dict[str, Download] = {}

        def discard(track: Track, reason: str, file: Path) -> None:
            self._log(f"Descartado ({track.display}): {reason} [{file.name}]")
            attempts.setdefault(track.key, []).append(f"{label}: {reason}")
            file.unlink(missing_ok=True)

        valid = {".mp3"} if mode is SearchMode.MP3 else audio.LOSSLESS
        for index, track in enumerate(todo, start=1):
            folder = staging / str(index)
            files = (
                [f for f in folder.glob("*") if f.suffix.lower() in valid]
                if folder.is_dir()
                else []
            )
            if not files:
                continue
            file = files[0]
            ext = file.suffix.lower()
            info = audio.probe(file)
            if info is None:
                discard(track, "Archivo ilegible.", file)
                continue
            if ext == ".wav" and not info.codec.startswith("pcm"):
                discard(track, f"WAV falso (por dentro es {info.codec}).", file)
                continue
            if mode is SearchMode.MP3 and info.kbps < MIN_MP3_KBPS:
                discard(track, f"MP3 a {info.kbps:.0f} kbps.", file)
                continue
            other = RE_OTHER_VERSION.search(file.stem)
            if other and not track.remix and not RE_OTHER_VERSION.search(track.display):
                discard(track, f"Es otra versión ({other.group(0)}).", file)
                continue
            duration, reference = info.duration, track.duration
            if reference and duration < reference - settings.short_margin_s:
                discard(track, f"Demasiado corto ({duration:.0f} s frente a {reference} s).", file)
                continue
            if "extended" in file.stem.lower().replace("_", " "):
                category = Category.EXTENDED
            elif reference and duration >= reference + settings.longer_extra_s:
                category = Category.LONGER
            else:
                category = Category.ORIGINAL
            if mode in (SearchMode.BY_NAME, SearchMode.BY_LENGTH) and category is Category.ORIGINAL:
                discard(
                    track,
                    f"No es más larga que la de Spotify ({duration:.0f} s frente a {reference} s).",
                    file,
                )
                continue

            base = final_name(track, category, file.stem)
            if mode is SearchMode.MP3:
                target = unique_path(music, base, ".mp3")
                shutil.move(file, target)
                quality = f"MP3 {info.kbps:.0f} kbps"
            else:
                target = unique_path(music, base, ".wav")
                if ext == ".wav":
                    shutil.move(file, target)
                elif audio.to_wav(file, target, info.bits):
                    file.unlink(missing_ok=True)
                else:
                    discard(track, "Falló la conversión a WAV.", file)
                    continue
                quality = info.describe(ext)
            results[track.key] = Download(
                category=category,
                is_mp3=mode is SearchMode.MP3,
                path=str(target),
                quality=quality,
                file_duration=round(duration),
                search_mode=mode.value,
                source_name=file.name,
                date=now(),
            )
            self._log(f"Guardado [{quality}]: {target.name}")
        return results

    def _note_failures(
        self,
        log_file: Path,
        todo: list[Track],
        mode: SearchMode,
        results: dict[str, Download],
        attempts: dict[str, list[str]],
    ) -> None:
        try:
            text = log_file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return
        reasons = soulseek.failure_reasons(text)
        for track in todo:
            if track.key in results:
                continue
            reason = reasons.get(soulseek.search_name(track, mode).lower())
            if reason:
                attempts.setdefault(track.key, []).append(
                    f"{PASS_LABEL[mode]}: {soulseek.explain(reason, mode)}"
                )

    def _replace_mp3(self, results: dict[str, Download], downloads: dict[str, Download]) -> None:
        """Si un track que tenías en MP3 se ha conseguido sin pérdida, el MP3 va a la Papelera."""
        for key, new in results.items():
            old = downloads.get(key)
            if old is None or not old.is_mp3 or new.is_mp3:
                continue
            old_path = Path(old.path)
            if old_path.is_file() and library.send_to_recycle_bin(old_path):
                self._log(f"Ya está en WAV; el MP3 va a la Papelera: {old_path.name}")

    def _summary(
        self,
        searched: list[Track],
        found: dict[str, Download],
        previous: dict[str, Download],
        attempts: dict[str, list[str]],
        started: str,
        status: str,
    ) -> Batch:
        downloaded, missing = [], []
        for t in searched:
            d = found.get(t.key)
            if d is not None:
                old = previous.get(t.key)
                downloaded.append(
                    BatchItem(
                        key=t.key,
                        name=Path(d.path).stem,
                        category=d.category,
                        is_mp3=d.is_mp3,
                        quality=d.quality,
                        replaced_mp3=bool(old and old.is_mp3),
                    )
                )
                continue
            tried = attempts.get(t.key, [])
            old = previous.get(t.key)
            if old is not None and old.is_mp3:
                reason = "No hay WAV; sigues teniendo el MP3."
            elif tried:
                reason = re.sub(r"^[^:]+: ", "", tried[-1])
            elif status != "done":
                reason = "No se llegó a buscar."
            else:
                reason = "Sin resultados."
            missing.append(BatchItem(key=t.key, name=t.display, reason=reason, attempts=tried))
        return Batch(
            started=started,
            finished=None if status == "running" else now(),
            status=status,
            searched=len(searched),
            downloaded=downloaded,
            missing=missing,
        )
