import { useEffect, useState } from 'react'
import { Maximize, Minimize } from 'lucide-react'
import { useRemote } from './useRemote'
import RemoteCursor from './RemoteCursor'
import Launcher from './panels/Launcher'
import Spotify from './panels/Spotify'
import Stats from './panels/Stats'
import System from './panels/System'
import WhatsApp from './panels/WhatsApp'

/** Hides the browser's bars. Browsers only allow this after a tap. */
function FullScreenButton() {
  const [full, setFull] = useState(Boolean(document.fullscreenElement))
  useEffect(() => {
    const update = () => setFull(Boolean(document.fullscreenElement))
    document.addEventListener('fullscreenchange', update)
    return () => document.removeEventListener('fullscreenchange', update)
  }, [])
  if (!document.fullscreenEnabled) return null
  const toggle = () => full ? document.exitFullscreen() : document.documentElement.requestFullscreen().catch(() => {})
  return (
    <button className="icon-button" aria-label={full ? 'Leave full screen' : 'Full screen'} onClick={toggle}>
      {full ? <Minimize size={18} /> : <Maximize size={18} />}
    </button>
  )
}

function Message({ title, children }) {
  return <main className="message" role="status"><h1>{title}</h1><p>{children}</p></main>
}

export default function App() {
  const { paired, connected, apps, notice, send } = useRemote()
  const { look, spotify, whatsapp, system, stats, launcher, windows } = apps

  if (!paired) return <Message title="Pair this phone">Start Sidedeck on your Mac, then scan the code it shows with your camera.</Message>
  if (!look) return <Message title="Connecting to your Mac">Check that Sidedeck is running and both devices are on the same Wi-Fi.</Message>

  const { panels } = look
  return (
    <main className="deck" style={{ '--accent': look.accent, '--icon': `${look.iconSize}px` }}>
      {/* "inert" blocks taps while there's nothing to send them to. */}
      <div className="columns" inert={!connected}>
        <div className="glass dock">
          {launcher && <Launcher state={launcher} windows={windows} showNames={look.showNames} send={send} />}
          <FullScreenButton />
        </div>
        <div className="middle">
          {panels.whatsapp && whatsapp && <WhatsApp state={whatsapp} send={send} />}
          {(panels.system || panels.media) && system &&
            <System recording={system.recording} showSystem={panels.system} showMedia={panels.media} send={send} />}
          {panels.stats && stats && <Stats state={stats} />}
        </div>
        {spotify && <Spotify state={spotify} system={system} send={send} />}
      </div>
      <RemoteCursor connected={connected} send={send} />
      {!connected ? <p className="toast" role="status">Lost your Mac. Reconnecting…</p>
        : notice && <p className="toast" role="status">{notice}</p>}
    </main>
  )
}
