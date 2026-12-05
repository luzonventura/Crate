# -*- mode: python ; coding: utf-8 -*-
# Empaquetado con PyInstaller. Genera la carpeta dist/Crate con
#   Crate.exe      la app de escritorio (sin consola)
#   crate-cli.exe  la misma app desde la terminal
#
# Sockseek va dentro (tools/sockseek/sockseek.exe). ffmpeg y ffprobe solo si
# CRATE_FFMPEG_DIR apunta a una carpeta que los tenga; si no, se usan los del PATH.
#
# Se construye con:  uv run python scripts/build_app.py

import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

HERE = Path(SPECPATH)
BACKEND = HERE.parent
ROOT = BACKEND.parent
SRC = BACKEND / "src"
ASSETS = SRC / "crate" / "app" / "assets"
ICON = ASSETS / "crate.ico"
FRONTEND = ROOT / "frontend" / "dist"
SOCKSEEK = ROOT / "tools" / "sockseek" / "sockseek.exe"

if not (FRONTEND / "index.html").is_file():
    raise SystemExit("Falta frontend/dist: ejecuta antes `npm run build` en frontend/.")
if not SOCKSEEK.is_file():
    raise SystemExit(f"Falta {SOCKSEEK}: ejecuta antes `uv run python scripts/fetch_sockseek.py`.")

# Los programas externos van tal cual a la carpeta «bin» del paquete (ver crate.paths).
tools = [(str(SOCKSEEK), "bin"), (str(SOCKSEEK.with_name("LICENSE")), "bin/sockseek-license")]
if ffmpeg_dir := os.environ.get("CRATE_FFMPEG_DIR"):
    for tool in ("ffmpeg.exe", "ffprobe.exe"):
        path = Path(ffmpeg_dir) / tool
        if not path.is_file():
            raise SystemExit(f"CRATE_FFMPEG_DIR no contiene {tool}")
        tools.append((str(path), "bin"))

datas = [(str(FRONTEND), "frontend"), (str(ASSETS), "crate/app/assets")]
common = dict(
    pathex=[str(SRC)],
    hiddenimports=[*collect_submodules("crate"), *collect_submodules("keyring.backends")],
    excludes=["tkinter", "pytest", "mypy", "ruff"],
    noarchive=False,
)

# Los programas van como datos: se copian tal cual, sin analizar sus dependencias.
app = Analysis([str(HERE / "app_entry.py")], datas=datas + tools, **common)
cli = Analysis([str(HERE / "cli_entry.py")], datas=datas, **common)
version = str(HERE / "version_info.txt")

app_exe = EXE(
    PYZ(app.pure),
    app.scripts,
    [],
    exclude_binaries=True,
    name="Crate",
    console=False,
    icon=str(ICON),
    version=version,
)
cli_exe = EXE(
    PYZ(cli.pure),
    cli.scripts,
    [],
    exclude_binaries=True,
    name="crate-cli",
    console=True,
    icon=str(ICON),
    version=version,
)

coll = COLLECT(
    app_exe,
    app.binaries,
    app.datas,
    cli_exe,
    cli.binaries,
    cli.datas,
    name="Crate",
)
