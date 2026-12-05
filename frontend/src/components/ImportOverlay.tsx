// Mientras se importa una playlist: la marca de Crate en movimiento (el anillo gira y la flecha
// cae dentro), el nombre de la playlist y qué está pasando. Sale en cuanto hay archivo elegido
// (no mientras el diálogo está abierto) y se va cuando la biblioteca ya está al día.

import { useApp } from '../state/context'

export function ImportOverlay() {
  const { importing } = useApp()
  if (importing === null) return null
  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed inset-0 z-[60] flex items-center justify-center bg-ink/95 p-8"
    >
      <div className="relative flex animate-rise flex-col items-center text-center">
        <span
          aria-hidden
          className="pointer-events-none absolute top-14 left-1/2 size-80 -translate-x-1/2 -translate-y-1/2 rounded-full bg-[radial-gradient(circle,rgb(109_61_242/0.35),transparent_65%)]"
        />
        {/* El anillo va en su propio SVG y gira el elemento entero: así gira siempre sobre su
            centro (girar un trozo de dentro de un SVG con viewBox desplazado no es fiable). */}
        <div aria-hidden className="relative size-28">
          <svg viewBox="40 40 176 176" className="absolute inset-0 size-full overflow-visible">
            <circle
              cx="128"
              cy="128"
              r="72"
              fill="none"
              stroke="var(--color-signal)"
              strokeOpacity="0.12"
              strokeWidth="26"
            />
          </svg>
          <svg
            viewBox="40 40 176 176"
            className="absolute inset-0 size-full animate-orbit overflow-visible"
          >
            <path
              d="M 198.91 115.50 A 72 72 0 1 1 140.50 57.09"
              fill="none"
              stroke="var(--color-signal)"
              strokeWidth="26"
              strokeLinecap="round"
            />
          </svg>
          <svg
            viewBox="40 40 176 176"
            className="absolute inset-0 size-full animate-drop overflow-visible"
          >
            <path
              d="M 128 98 V 156 M 103 131 L 128 156 L 153 131"
              fill="none"
              stroke="var(--color-orchid)"
              strokeWidth="22"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </div>
        <p className="label mt-10 text-signal">Importando playlist</p>
        <p className="display mt-3 max-w-[16ch] text-[clamp(2.5rem,6vw,4.5rem)] leading-none break-words">
          {importing}
        </p>
        <p className="voice mt-4 text-xl text-fog">
          Leyendo los tracks y comparándolos con tu carpeta…
        </p>
      </div>
    </div>
  )
}
