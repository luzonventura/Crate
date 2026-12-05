"""Procesos externos sin ventana de consola y con forma de pararlos del todo."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def run(
    args: Sequence[str | Path], timeout: float | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(a) for a in args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=NO_WINDOW,
        check=False,
    )


def spawn(args: Sequence[str | Path], cwd: Path | None = None) -> subprocess.Popen[str]:
    """Lanza un proceso con la salida (stdout + stderr) en una tubería de texto."""
    return subprocess.Popen(
        [str(a) for a in args],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=NO_WINDOW,
    )


def kill_tree(process: subprocess.Popen[str]) -> None:
    """Para un proceso y sus hijos (``terminate`` solo pararía el primero)."""
    if process.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            capture_output=True,
            creationflags=NO_WINDOW,
            check=False,
        )
    else:
        process.terminate()
