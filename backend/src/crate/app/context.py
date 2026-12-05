"""Montaje de la app: datos, ajustes, descarga, servidor local y API del puente."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from logging.handlers import RotatingFileHandler
from pathlib import Path

from crate.app.bridge import Api
from crate.app.server import LocalServer
from crate.app.sync import SyncManager
from crate.paths import data_dir
from crate.settings import SecretBackend, SettingsStore
from crate.store import Store

log = logging.getLogger(__name__)


@dataclass
class AppContext:
    store: Store
    settings: SettingsStore
    sync: SyncManager
    server: LocalServer
    api: Api

    def close(self) -> None:
        self.sync.shutdown()
        self.server.close()


def setup_logging(folder: Path) -> Path:
    """Registro de la app en ``<datos>/logs/crate.log`` (rota a 1 MB, guarda 3)."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "crate.log"
    handler = RotatingFileHandler(path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    return path


def create_app(
    root: Path | None = None,
    *,
    secrets: SecretBackend | None = None,
    log_to_file: bool = True,
) -> AppContext:
    folder = root or data_dir()
    folder.mkdir(parents=True, exist_ok=True)
    store = Store(folder)
    if log_to_file:
        setup_logging(store.logs_dir)
    settings = SettingsStore(folder, secrets)
    sync = SyncManager(store, settings)
    server = LocalServer()
    log.info("Crate iniciado")
    return AppContext(store, settings, sync, server, Api(store, settings, sync, server))
