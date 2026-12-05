import { useEffect } from 'react'

import { DropOverlay } from './components/DropOverlay'
import { ImportOverlay } from './components/ImportOverlay'
import { Player } from './components/Player'
import { Shell } from './components/Shell'
import { Toasts } from './components/Toasts'
import { interceptLinks, useRoute } from './lib/router'
import { Library } from './screens/Library'
import { Settings } from './screens/Settings'
import { Sync } from './screens/Sync'
import { AppProvider } from './state/AppProvider'

export default function App() {
  const route = useRoute()
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [route.name])
  useEffect(() => interceptLinks(), [])
  return (
    <AppProvider>
      <Shell route={route}>
        {route.name === 'library' && <Library />}
        {route.name === 'sync' && <Sync />}
        {route.name === 'settings' && <Settings />}
      </Shell>
      <Player />
      <Toasts />
      <DropOverlay />
      <ImportOverlay />
    </AppProvider>
  )
}
