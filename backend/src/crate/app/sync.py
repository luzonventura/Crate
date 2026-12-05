"""La descarga en segundo plano, con su progreso enviado a la ventana.

Solo puede haber una descarga a la vez. El progreso se manda como mucho unas cuatro veces por
segundo (Sockseek escribe muchas líneas seguidas y la interfaz no necesita cada una).

Eventos:

* ``{"type": "sync", "progress": {...}, "lines": [...]}``: estado y líneas nuevas del registro.
* ``{"type": "sync_finished", "batch": {...} | None, "error": str | None, "check_only": bool}``.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Any

from crate.engine import Progress, SyncEngine, SyncError, SyncOptions
from crate.paths import MissingProgramError
from crate.settings import SettingsStore
from crate.store import Store

log = logging.getLogger(__name__)

Listener = Callable[[dict[str, Any]], None]
EMIT_INTERVAL_S = 0.25


class SyncBusyError(RuntimeError):
    pass


class SyncManager:
    def __init__(self, store: Store, settings_store: SettingsStore) -> None:
        self._store = store
        self._settings = settings_store
        self._lock = threading.Lock()
        self._listeners: list[Listener] = []
        self._engine: SyncEngine | None = None
        self._thread: threading.Thread | None = None
        self._pending_lines: list[str] = []
        self._timer: threading.Timer | None = None

    # --- suscripción -----------------------------------------------------------------------

    def subscribe(self, listener: Listener) -> Callable[[], None]:
        with self._lock:
            self._listeners.append(listener)

        def unsubscribe() -> None:
            with self._lock:
                if listener in self._listeners:
                    self._listeners.remove(listener)

        return unsubscribe

    def _emit(self, event: dict[str, Any]) -> None:
        with self._lock:
            listeners = list(self._listeners)
        for listener in listeners:
            try:
                listener(event)
            except Exception:
                log.exception("un oyente de la descarga ha fallado")

    # --- estado ----------------------------------------------------------------------------

    @property
    def running(self) -> bool:
        thread = self._thread
        return thread is not None and thread.is_alive()

    def status(self) -> dict[str, Any]:
        engine = self._engine
        progress = engine.progress if engine else Progress()
        snapshot = progress.snapshot()
        snapshot["running"] = snapshot["running"] or self.running
        return {"progress": snapshot, "log": list(progress.log)}

    # --- control ---------------------------------------------------------------------------

    def start(self, options: SyncOptions) -> dict[str, Any]:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                raise SyncBusyError("Ya hay una descarga en marcha.")
            engine = SyncEngine(
                self._store, self._settings, on_change=self._on_change, on_log=self._on_log
            )
            engine.check_ready(options)  # los errores de «falta algo» salen al momento
            engine.progress.running = True
            engine.progress.check_only = options.check_only
            self._engine = engine
            self._pending_lines = []
            self._thread = threading.Thread(
                target=self._run, args=(engine, options), name="crate-sync", daemon=True
            )
            self._thread.start()
        return self.status()

    def stop(self) -> None:
        engine = self._engine
        if engine is not None and self.running:
            engine.stop()

    def shutdown(self, timeout: float = 5.0) -> None:
        """Al cerrar la ventana: para la descarga y espera un poco a que se recoja."""
        self.stop()
        thread = self._thread
        if thread is not None:
            thread.join(timeout)

    def _run(self, engine: SyncEngine, options: SyncOptions) -> None:
        error: str | None = None
        batch = None
        try:
            batch = engine.run(options)
        except (SyncError, MissingProgramError) as exc:
            error = str(exc)
        except Exception:
            log.exception("la descarga ha fallado")
            error = "La descarga se ha parado por un error inesperado. Mira el registro."
        finally:
            engine.progress.running = False
            if engine.progress.phase != "idle":
                engine.progress.phase = "idle"
                engine.progress.message = error or ""
        self._flush()
        self._emit(
            {
                "type": "sync_finished",
                "batch": batch.model_dump(mode="json") if batch else None,
                "error": error,
                "check_only": options.check_only,
            }
        )

    # --- progreso agrupado -----------------------------------------------------------------

    def _on_change(self, _progress: Progress) -> None:
        self._schedule()

    def _on_log(self, line: str) -> None:
        with self._lock:
            self._pending_lines.append(line)
        self._schedule()

    def _schedule(self) -> None:
        with self._lock:
            if self._timer is not None:
                return
            self._timer = threading.Timer(EMIT_INTERVAL_S, self._flush)
            self._timer.daemon = True
            self._timer.start()

    def _flush(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None
            lines, self._pending_lines = self._pending_lines, []
            engine = self._engine
        if engine is None:
            return
        snapshot = engine.progress.snapshot()
        snapshot["running"] = snapshot["running"] and self.running
        self._emit({"type": "sync", "progress": snapshot, "lines": lines})
