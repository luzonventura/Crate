"""Ajustes de Crate.

* Los valores normales van a ``<datos>/settings.json``.
* La contraseña de Soulseek va al almacén de credenciales del sistema (en Windows, el
  Administrador de credenciales) mediante ``keyring``. Nunca se escribe en disco en claro ni
  se devuelve a la interfaz: solo se dice si está guardada. Para cada descarga se le pasa a
  Sockseek en un archivo temporal que se borra al terminar (ver ``crate.soulseek``).
"""

from __future__ import annotations

import contextlib
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel, Field, ValidationError, field_validator

from crate.store import read_json, write_json

KEYRING_SERVICE = "Crate"
PASSWORD_ENTRY = "soulseek_password"  # noqa: S105 - nombre de la entrada, no la contraseña
MAX_TEXT = 1024


class Settings(BaseModel):
    # Dónde se guarda lo que se descarga, y donde se mira lo que ya tienes.
    music_dir: str = ""
    soulseek_user: str = Field(default="", max_length=64)
    # Lo que no existe en WAV, FLAC ni AIFF se baja en MP3 de 320 kbps.
    mp3_fallback: bool = True
    # En cada descarga se vuelve a buscar en WAV lo que tienes en MP3.
    retry_mp3_as_wav: bool = False
    # Avanzado
    concurrent_downloads: int = Field(default=2, ge=1, le=8)
    queue_wait_s: int = Field(default=180, ge=30, le=1800)
    short_margin_s: int = Field(default=15, ge=0, le=120)
    longer_extra_s: int = Field(default=20, ge=5, le=180)
    longer_window_s: int = Field(default=150, ge=30, le=600)

    @field_validator("music_dir", "soulseek_user")
    @classmethod
    def _single_line(cls, value: str) -> str:
        value = value.strip().strip('"')
        if "\n" in value or "\r" in value or len(value) > MAX_TEXT:
            raise ValueError("texto no válido")
        return value

    @property
    def music_path(self) -> Path | None:
        return Path(self.music_dir) if self.music_dir else None


EDITABLE_FIELDS = frozenset(Settings.model_fields)


class SettingsError(ValueError):
    pass


class SecretBackend(Protocol):
    def get_password(self, service: str, username: str) -> str | None: ...
    def set_password(self, service: str, username: str, password: str) -> None: ...
    def delete_password(self, service: str, username: str) -> None: ...


class KeyringSecrets:
    """Almacén de credenciales del sistema operativo."""

    def get_password(self, service: str, username: str) -> str | None:
        import keyring

        value = keyring.get_password(service, username)
        return value if isinstance(value, str) else None

    def set_password(self, service: str, username: str, password: str) -> None:
        import keyring

        keyring.set_password(service, username, password)

    def delete_password(self, service: str, username: str) -> None:
        import keyring
        from keyring.errors import PasswordDeleteError

        with contextlib.suppress(PasswordDeleteError):
            keyring.delete_password(service, username)


class MemorySecrets:
    """Almacén en memoria para los tests."""

    def __init__(self) -> None:
        self.values: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, username: str) -> str | None:
        return self.values.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        self.values[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        self.values.pop((service, username), None)


class SettingsStore:
    def __init__(self, root: Path, secrets: SecretBackend | None = None) -> None:
        self.root = root
        self._secrets = secrets or KeyringSecrets()

    @property
    def path(self) -> Path:
        return self.root / "settings.json"

    def load(self) -> Settings:
        raw = read_json(self.path, {})
        stored = (
            {k: v for k, v in raw.items() if k in EDITABLE_FIELDS} if isinstance(raw, dict) else {}
        )
        try:
            return Settings(**stored)
        except ValidationError:
            # Un valor roto no impide arrancar: se descartan los que no valen.
            valid = {}
            for key, value in stored.items():
                try:
                    Settings(**{key: value})
                except ValidationError:
                    continue
                valid[key] = value
            return Settings(**valid)

    def update(self, changes: dict[str, Any]) -> Settings:
        unknown = set(changes) - EDITABLE_FIELDS
        if unknown:
            raise SettingsError(f"Ajustes desconocidos: {', '.join(sorted(unknown))}")
        merged = {**self.load().model_dump(), **changes}
        try:
            settings = Settings(**merged)
        except ValidationError as exc:
            fields = ", ".join(str(e["loc"][0]) for e in exc.errors() if e.get("loc"))
            raise SettingsError(f"Valor no válido en: {fields}") from exc
        if "music_dir" in changes and settings.music_dir:
            folder = Path(settings.music_dir).expanduser()
            if not folder.is_absolute() or not folder.is_dir():
                raise SettingsError(f"No existe la carpeta {settings.music_dir}")
            if folder.resolve().is_relative_to(self.root.resolve()):
                raise SettingsError("Elige tu carpeta de música, no la carpeta de datos de Crate.")
            settings = settings.model_copy(update={"music_dir": str(folder.resolve())})
        write_json(self.path, settings.model_dump())
        return settings

    # --- contraseña de Soulseek ------------------------------------------------------------

    def password(self) -> str | None:
        return self._secrets.get_password(KEYRING_SERVICE, PASSWORD_ENTRY) or None

    def set_password(self, value: str | None) -> None:
        if value and (len(value) > MAX_TEXT or "\n" in value):
            raise SettingsError("Contraseña no válida.")
        if value:
            self._secrets.set_password(KEYRING_SERVICE, PASSWORD_ENTRY, value)
        else:
            self._secrets.delete_password(KEYRING_SERVICE, PASSWORD_ENTRY)

    def public_view(self, settings: Settings | None = None) -> dict[str, Any]:
        """Lo que puede ver la interfaz: los valores y si la contraseña está guardada."""
        current = settings or self.load()
        folder = current.music_path
        return {
            "values": current.model_dump(),
            "has_password": self.password() is not None,
            "music_dir_exists": bool(folder and folder.is_dir()),
            "defaults": Settings().model_dump(),
        }
