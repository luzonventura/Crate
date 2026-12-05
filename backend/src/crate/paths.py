"""Dónde vive cada cosa: los datos de la app y los programas que usa (Sockseek, ffmpeg).

* Datos: ``%LOCALAPPDATA%\\Crate`` (ajustes, registro de descargas, última descarga, cachés y
  registros). Se puede cambiar con la variable de entorno ``CRATE_DATA_DIR`` (tests).
* Programas: primero los que van dentro del ejecutable (carpeta ``bin`` del paquete de
  PyInstaller); en desarrollo, ``tools/`` en la raíz del proyecto; si no, el ``PATH``.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from crate import APP_NAME

PROJECT_ROOT = Path(__file__).resolve().parents[3]
EXE_SUFFIX = ".exe" if sys.platform == "win32" else ""


def data_dir() -> Path:
    if override := os.environ.get("CRATE_DATA_DIR"):
        return Path(override)
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / APP_NAME


def bundle_dir() -> Path | None:
    """Carpeta de recursos del ejecutable de PyInstaller (``None`` en desarrollo)."""
    bundle = getattr(sys, "_MEIPASS", None)
    return Path(bundle) if bundle else None


def find_program(name: str) -> Path | None:
    """Localiza ``sockseek``, ``ffmpeg`` o ``ffprobe``."""
    filename = f"{name}{EXE_SUFFIX}"
    candidates: list[Path] = []
    if bundle := bundle_dir():
        candidates.append(bundle / "bin" / filename)
    candidates.append(PROJECT_ROOT / "tools" / name / filename)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    found = shutil.which(name)
    return Path(found) if found else None


class MissingProgramError(RuntimeError):
    pass


def require_program(name: str) -> Path:
    path = find_program(name)
    if path is None:
        hints = {
            "sockseek": "Descárgalo de github.com/fiso64/sockseek y déjalo en tools/sockseek/.",
            "ffmpeg": "Instálalo y añádelo al PATH (o usa el ejecutable de Crate, que lo trae).",
            "ffprobe": "Viene con ffmpeg: instálalo y añádelo al PATH.",
        }
        raise MissingProgramError(f"No se encuentra {name}. {hints.get(name, '')}".strip())
    return path
