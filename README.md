<p align="center">
  <img src="backend/src/crate/app/assets/crate-256.png" width="96" alt="Crate" />
</p>

<h1 align="center">Crate</h1>

<p align="center">Tu playlist de Spotify, en tu carpeta de música. En WAV y en su versión más larga.</p>

<p align="center">
  <a href="https://github.com/luzonventura/Crate/actions/workflows/ci.yml"><img src="https://github.com/luzonventura/Crate/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licencia-MIT-blue.svg" alt="Licencia: MIT" /></a>
  <img src="https://img.shields.io/badge/python-3.12-blue.svg" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/plataforma-Windows-0078D6.svg" alt="Windows" />
</p>

---

Crate compara una playlist de Spotify con tu carpeta de música y descarga lo que te falta, en la
mejor versión que encuentre. Es de la misma familia que [Wave](https://github.com/luzonventura/SetID):
Crate guarda tus tracks y Wave te dice qué suena en un set.

- **App de escritorio** (React en WebView2) y **CLI**.
- **Lo que ya tienes no se descarga.** Mira tu carpeta (nombres y etiquetas) antes de buscar.
  Si un archivo podría ser un track pero no dice el artista, te pregunta «¿Es la misma?».
- **Cuatro pasadas**, de la mejor versión a la más sencilla:
  1. **Extended**, por su nombre.
  2. **Más larga**: cualquier versión que dure más que la de Spotify.
  3. **Original**: la misma que en Spotify.
  4. **MP3 320**: solo lo que no existe sin pérdida (se puede desactivar).
- **Todo en WAV.** FLAC y AIFF se convierten sin pérdida. Si más adelante aparece en WAV algo que
  tenías en MP3, el MP3 va a la Papelera.
- **Nombres limpios:** `Artistas - Título (Versión).wav`, en tu carpeta, sin subcarpetas.
- **Resumen de cada descarga:** lo que se ha descargado y lo que falta, con el motivo.
- **Escucha** tus tracks dentro de la app, sin salir de la biblioteca.

> [!WARNING]
> Herramienta de uso personal. Descarga solo música que tengas derecho a tener.

## Requisitos

- Windows 10/11 con WebView2 (viene con Windows 11)
- Python 3.12 y [uv](https://docs.astral.sh/uv/)
- Node.js 22 o superior (solo para compilar la interfaz)
- `ffmpeg` y `ffprobe` en el PATH
- [Sockseek](https://github.com/fiso64/sockseek), el cliente de Soulseek que hace las
  búsquedas (lo descarga la instalación, abajo)
- Una cuenta de Soulseek: si no tienes, basta con inventar un usuario y una contraseña, y se
  crea la primera vez que entras

## Instalación

```powershell
git clone https://github.com/luzonventura/Crate.git
cd Crate\frontend
npm ci
npm run build
cd ..\backend
uv sync
uv run python scripts/fetch_sockseek.py   # Sockseek en tools\sockseek\
```

## Uso

### App de escritorio

```powershell
cd backend
uv run crate-app
```

La primera vez, **Monta tu caja** te guía en tres pasos:

1. **Tu carpeta de música**: donde guardas tus tracks. Crate deja ahí lo nuevo.
2. **Tu playlist**: expórtala de Spotify con [Exportify](https://watsonbox.github.io/exportify/) y
   elige el `.csv` (o suéltalo encima de la ventana).
3. **Tu cuenta de Soulseek**: la contraseña se guarda en el Administrador de credenciales de
   Windows, nunca en un archivo.

Después, en **Descargar**, pulsa **Empezar a descargar**. Cuando añadas tracks en Spotify,
vuelve a exportar la playlist e impórtala en **Ajustes**: lo ya descargado se conserva.

### Ejecutable

```powershell
cd backend
uv run python scripts/build_app.py --shortcuts
```

Genera `backend\dist\Crate\` con `Crate.exe` (la app) y `crate-cli.exe` (la CLI), con Sockseek
dentro, y crea accesos directos en Inicio y en el Escritorio. Sin `--shortcuts` solo construye;
con `--with-ffmpeg` también incluye ffmpeg y ffprobe (unos 270 MB más). La
[CI](https://github.com/luzonventura/Crate/actions/workflows/ci.yml) publica este mismo
ejecutable como artefacto (`Crate-windows`) en cada push.

### CLI

```powershell
cd backend
uv run crate import "C:\ruta\a\mi-playlist.csv"   # importa la exportación de Exportify
uv run crate status                              # cuántos tienes de la playlist
uv run crate sync                                # descarga lo que falta
uv run crate sync --limit 20 --from-end          # solo los 20 últimos que añadiste
uv run crate sync --check                        # solo revisa tu carpeta, sin descargar
```

La CLI usa los mismos datos y ajustes que la app.

## Desarrollo

Para trabajar en la interfaz sin el motor, `npm run dev` en `frontend\` abre la app en el
navegador con datos de ejemplo (añade `?fresh` a la URL para ver los primeros pasos).

```powershell
# Backend
cd backend
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest

# Frontend
cd frontend
npm run format:check
npm run lint
npm run typecheck
npm test
```

Los tests de una descarga completa usan Sockseek en modo sin conexión (sin tocar la red de
Soulseek) y se omiten si no está en `tools\sockseek\`; los que convierten audio necesitan ffmpeg.

### Estructura

| Carpeta | Contenido |
|---------|-----------|
| `backend/src/crate/` | El motor: playlist, tu carpeta, búsqueda, conversión y nombres. |
| `backend/src/crate/app/` | La ventana (pywebview), el puente con la interfaz y el servidor local. |
| `backend/scripts/` | Descargar Sockseek, construir el ejecutable y regenerar el logo. |
| `backend/packaging/` | Configuración de PyInstaller. |
| `frontend/src/` | La interfaz (React, TypeScript, Tailwind). |

### Datos

Todo lo de la app vive en `%LOCALAPPDATA%\Crate`: ajustes, playlist importada, registro de
descargas, caché de tu carpeta y registros. Tu música solo está en tu carpeta de música.

## Seguridad

El modelo de amenazas y cómo comunicar un problema están en [SECURITY.md](SECURITY.md).

## Licencia

[MIT](LICENSE)
