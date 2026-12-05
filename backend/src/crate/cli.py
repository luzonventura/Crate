"""Crate desde la terminal.

crate import playlist.csv          importa la exportación de Exportify
crate sync                         descarga lo que falta
crate sync --limit 20 --from-end   solo los 20 últimos que añadiste
crate sync --check                 solo revisa tu carpeta, sin descargar
crate status                       cuántos tienes de la playlist
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from crate import __version__, overview
from crate.engine import SyncEngine, SyncError, SyncOptions
from crate.paths import MissingProgramError, data_dir
from crate.playlist import PlaylistError
from crate.settings import SettingsStore
from crate.store import Batch, Store


def _stores() -> tuple[Store, SettingsStore]:
    root = data_dir()
    return Store(root), SettingsStore(root)


def _print_batch(batch: Batch) -> None:
    print(
        f"\nEn esta descarga: {batch.searched} buscados · {len(batch.downloaded)} descargados · "
        f"{len(batch.missing)} sin conseguir"
    )
    for item in batch.downloaded:
        print(f"  + {item.name}  [{item.quality}]")
    for item in batch.missing:
        print(f"  - {item.name}\n      {item.reason}")


def _sync(args: argparse.Namespace) -> int:
    store, settings = _stores()
    engine = SyncEngine(store, settings, on_log=lambda line: print(line, flush=True))
    options = SyncOptions(
        limit=args.limit, from_end=args.from_end, check_only=args.check, mock_dir=args.mock
    )
    try:
        batch = engine.run(options)
    except KeyboardInterrupt:
        engine.stop()
        print("\nParada.")
        return 130
    if batch is not None:
        _print_batch(batch)
    return 0


def _status(_args: argparse.Namespace) -> int:
    store, settings = _stores()
    data = overview.build(store, settings)
    counts = data["counts"]
    have = data["total"] - counts["missing"]
    print(
        f"{have} de {data['total']} · Extended {counts['extended']} · Más larga "
        f"{counts['longer']} · Original {counts['original']} · MP3 {counts['mp3']} · "
        f"Ya la tenías {counts['owned']} · Faltan {counts['missing']}"
    )
    return 0


def _import(args: argparse.Namespace) -> int:
    store, _ = _stores()
    info = store.import_playlist(args.csv)
    print(f"Playlist «{info.name}»: {info.tracks} tracks.")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            # UTF-8 siempre: en Windows, al redirigir la salida, Python usaría cp1252.
            reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        prog="crate", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--version", action="version", version=f"Crate {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    sync = sub.add_parser("sync", help="descarga lo que falta de la playlist")
    sync.add_argument("--limit", type=int, help="solo los N primeros tracks")
    sync.add_argument("--from-end", action="store_true", help="empezar por lo último añadido")
    sync.add_argument("--check", action="store_true", help="solo revisar, sin descargar")
    sync.add_argument("--mock", type=Path, help=argparse.SUPPRESS)  # pruebas sin conexión
    sync.set_defaults(func=_sync)

    sub.add_parser("status", help="cuántos tienes de la playlist").set_defaults(func=_status)

    imp = sub.add_parser("import", help="importa una exportación de Exportify")
    imp.add_argument("csv", type=Path)
    imp.set_defaults(func=_import)

    args = parser.parse_args(argv)
    try:
        code: int = args.func(args)
    except (SyncError, MissingProgramError, PlaylistError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return code


if __name__ == "__main__":
    sys.exit(main())
