# Seguridad de Crate

Crate es una app de escritorio de uso personal para Windows. No tiene servidor ni cuentas
propias: todo corre en el equipo del usuario, que es a la vez el único usuario y el
administrador. Este documento resume el modelo de amenazas (STRIDE), las mitigaciones que hay en
el código y los riesgos que se aceptan.

## Comunicar un problema

No abras un *issue* público. Usa el reporte privado de vulnerabilidades de GitHub:
[Report a vulnerability](https://github.com/luzonventura/Crate/security/advisories/new). Indica
la versión o el commit afectado, los pasos para reproducirlo y el impacto. No publiques pruebas
de concepto antes de que haya una corrección.

## Alcance y fronteras de confianza

```mermaid
flowchart LR
    U["Usuario"] --> UI["Interfaz React<br/>(WebView2, CSP)"]
    UI -- "puente pywebview<br/>(frontera 1)" --> API["Api (bridge.py)"]
    API --> CORE["SyncManager · SyncEngine"]
    CORE -- "procesos sin shell<br/>(frontera 2)" --> EXT["Sockseek · ffmpeg · ffprobe"]
    EXT -- "archivos de terceros<br/>(frontera 3)" --> NET["Red Soulseek"]
    MEDIA["Servidor local (localhost)<br/>interfaz y audio"] -- "sirve<br/>(frontera 4)" --> UI
    CORE --> DATA[("%LOCALAPPDATA%\Crate<br/>settings.json · playlist<br/>registros")]
    CORE --> MUSIC[("Tu carpeta de música")]
    API --> CRED["Administrador de<br/>credenciales"]
```

| Activo | Dónde vive |
|--------|------------|
| Contraseña de Soulseek | Administrador de credenciales de Windows (`keyring`, servicio `Crate`) |
| Playlist, registro de descargas y ajustes | `%LOCALAPPDATA%\Crate` (JSON) |
| Tu música | Tu carpeta de música |
| Integridad del equipo | Procesos externos lanzados por la app |

**Entradas no confiables:** la exportación de Exportify que importa el usuario (títulos,
artistas…), los nombres y el contenido de los archivos que baja Sockseek de otros usuarios de
la red y la salida de Sockseek, ffmpeg y ffprobe.

**Fuera de alcance:** un atacante con acceso al usuario de Windows (puede leer los datos y el
Administrador de credenciales igual que la app) y la seguridad de WebView2, Python, Sockseek o
ffmpeg en sí mismos.

## STRIDE

### Spoofing (suplantación)

| Amenaza | Mitigación |
|---------|------------|
| La ventana carga una web remota que se hace pasar por la interfaz y usa el puente con Python | La ventana solo carga la interfaz compilada (`frontend/dist`) desde el servidor local de la app o, en desarrollo, `CRATE_DEV_URL`, que solo admite `http://localhost` o `127.0.0.1` (`app/desktop.py`, `dev_url`). `OPEN_EXTERNAL_LINKS_IN_BROWSER`, `ALLOW_FILE_URLS` y `ALLOW_DOWNLOADS` están desactivados. |
| Una web abierta en el navegador habla con el servidor local (*DNS rebinding*) | El servidor solo escucha en el loopback, en un puerto aleatorio, solo acepta `GET` y `HEAD`, y exige que la cabecera `Host` sea la suya (`app/server.py`). |
| Un enlace de la interfaz abre un sitio inesperado | Solo se abren en el navegador URLs `https` de una lista blanca exacta de hosts (`app/bridge.py`, `is_allowed_external`). |

### Tampering (manipulación)

| Amenaza | Mitigación |
|---------|------------|
| Un título de la playlist o un nombre de archivo inyecta código en la interfaz | React escapa todo el texto y ESLint prohíbe `dangerouslySetInnerHTML`. Los eventos de Python a la página se envían como JSON (`event_script`), que no puede romper la cadena. CSP estricta en el build (`frontend/vite.config.ts`). |
| Un nombre de la playlist inyecta argumentos o comandos en Sockseek | Los procesos se lanzan con lista de argumentos, sin shell (`crate.proc`). La búsqueda va a Sockseek en un CSV, no en la línea de comandos. |
| Un archivo de la red se hace pasar por audio o rompe la ruta de destino | Solo se aceptan las extensiones esperadas, y cada archivo pasa por `ffprobe` (duración y formato) antes de convertirlo con ffmpeg. El nombre final se construye con los datos de la playlist y se limpia de caracteres no válidos (`naming.safe_filename`). |
| Datos a medio escribir si la app se cierra | Todos los JSON se escriben en un temporal y se reemplazan de forma atómica (`store.write_json`). |

### Repudiation (repudio)

| Amenaza | Mitigación |
|---------|------------|
| No se sabe qué se descargó ni por qué falló algo | Cada descarga deja su registro de Sockseek en `logs\` y un resumen (descargados, sin conseguir y el motivo) en `last_batch.json`. La app escribe `logs\crate.log` con rotación. |

### Information disclosure (revelación de información)

| Amenaza | Mitigación |
|---------|------------|
| La contraseña de Soulseek acaba en un archivo, en un registro o en la interfaz | Se guarda en el Administrador de credenciales. La interfaz puede escribirla o borrarla, pero nunca leerla: solo recibe si está guardada. Sockseek la recibe en un `.conf` temporal en una carpeta propia que se borra al terminar (`soulseek.credentials_file`). `*.conf` está en `.gitignore`. |
| El servidor local sirve archivos del disco | Solo los archivos de la interfaz compilada y el audio que la app registra, cada uno tras un token aleatorio de 128 bits. En la URL no hay rutas del disco. |
| El puente permite leer o tocar cualquier archivo | Los métodos que reciben rutas solo aceptan archivos de tu carpeta de música o descargados por Crate (`Api._known_file`). |

### Denial of service (denegación de servicio)

| Amenaza | Mitigación |
|---------|------------|
| Dos descargas a la vez corrompen los datos | Solo puede haber una en marcha (`SyncManager`); cambiar de playlist durante una descarga se rechaza. |
| Una entrada enorme bloquea el puente | Los textos que llegan del puente tienen un límite de longitud y los números, un máximo. |
| Sockseek o ffmpeg se quedan colgados | Se pueden parar desde la interfaz; al cerrar la ventana se para la descarga y se termina el árbol de procesos. |

### Elevation of privilege (elevación de privilegios)

| Amenaza | Mitigación |
|---------|------------|
| Código de la página ejecuta comandos en el equipo | El puente solo expone métodos públicos de `Api`, sin nada que ejecute comandos arbitrarios; el estado interno va en atributos privados, que pywebview no expone. |
| Un archivo se borra sin querer | Crate nunca borra: envía a la Papelera de Windows, que se puede deshacer. |

## Riesgos aceptados

- **Lo que baja de la red es de otros usuarios.** Crate comprueba que sea audio válido, pero
  no puede garantizar su contenido. Se trata como cualquier archivo descargado.
- **Sockseek y ffmpeg** son programas de terceros que se instalan aparte; se confía en las
  versiones que elige el usuario.
- **Uso personal.** Descarga solo música que tengas derecho a tener.
