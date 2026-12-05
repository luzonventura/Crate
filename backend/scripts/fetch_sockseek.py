"""Descarga Sockseek (github.com/fiso64/sockseek) en ``tools/sockseek/``.

    uv run python scripts/fetch_sockseek.py

Sockseek es el cliente de Soulseek que hace las búsquedas y las descargas. No va en el
repositorio (es AGPL-3.0 y pesa más de 100 MB): este script baja la versión fijada para
Windows x64 de sus releases de GitHub, con su licencia, que el ejecutable de Crate incluye.
"""

from __future__ import annotations

import argparse
import io
import shutil
import urllib.request
import zipfile
from pathlib import Path

VERSION = "3.1.0"
REPO = "https://github.com/fiso64/sockseek"
ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "tools" / "sockseek"


def download(url: str) -> bytes:
    print(f"› {url}", flush=True)
    with urllib.request.urlopen(url, timeout=120) as response:  # noqa: S310 - URL fija https
        data: bytes = response.read()
    return data


def fetch(version: str, force: bool) -> Path:
    exe = TARGET / "sockseek.exe"
    if exe.is_file() and (TARGET / "LICENSE").is_file() and not force:
        print(f"Ya está: {exe}")
        return exe
    archive = download(f"{REPO}/releases/download/v{version}/sockseek_{version}_win-x64.zip")
    TARGET.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(archive)) as zf:
        names = {Path(name).name.lower(): name for name in zf.namelist()}
        if "sockseek.exe" not in names:
            raise SystemExit("El zip de la release no trae sockseek.exe.")
        with zf.open(names["sockseek.exe"]) as src, exe.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        license_name = names.get("license") or names.get("license.txt")
        if license_name:
            (TARGET / "LICENSE").write_bytes(zf.read(license_name))
    if not (TARGET / "LICENSE").is_file():
        raw = "https://raw.githubusercontent.com/fiso64/sockseek"
        (TARGET / "LICENSE").write_bytes(download(f"{raw}/v{version}/LICENSE"))
    print(f"Listo: {exe}")
    return exe


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default=VERSION, help=f"versión de Sockseek ({VERSION})")
    parser.add_argument("--force", action="store_true", help="descargar aunque ya esté")
    args = parser.parse_args()
    fetch(args.version, args.force)


if __name__ == "__main__":
    main()
