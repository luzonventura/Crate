// Al arrastrar un archivo sobre la ventana: «Suelta tu playlist». La importación la hace Python
// (es quien conoce la ruta real del archivo) y avisa con el evento `playlist_imported`.

import { useEffect, useState } from 'react'

import { DownloadIcon } from './ui'

export function DropOverlay() {
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    let depth = 0
    const hasFiles = (e: DragEvent) => e.dataTransfer?.types.includes('Files') ?? false
    const enter = (e: DragEvent) => {
      if (!hasFiles(e)) return
      depth++
      setVisible(true)
    }
    const leave = () => {
      depth = Math.max(0, depth - 1)
      if (depth === 0) setVisible(false)
    }
    const drop = () => {
      depth = 0
      setVisible(false)
    }
    const over = (e: DragEvent) => {
      if (hasFiles(e)) e.preventDefault()
    }
    window.addEventListener('dragenter', enter)
    window.addEventListener('dragleave', leave)
    window.addEventListener('dragover', over)
    window.addEventListener('drop', drop)
    return () => {
      window.removeEventListener('dragenter', enter)
      window.removeEventListener('dragleave', leave)
      window.removeEventListener('dragover', over)
      window.removeEventListener('drop', drop)
    }
  }, [])

  if (!visible) return null
  return (
    <div
      aria-hidden
      className="pointer-events-none fixed inset-0 z-[60] flex items-center justify-center bg-ink/85 p-8"
    >
      <div className="booth-glow flex size-full animate-rise flex-col items-center justify-center gap-6 border border-dashed border-signal text-center">
        <DownloadIcon width={40} height={40} className="text-signal" />
        <p className="display text-[clamp(3rem,7vw,6rem)]">Suelta tu playlist</p>
        <p className="voice text-2xl text-fog">el archivo .csv que descargaste de Exportify</p>
      </div>
    </div>
  )
}
