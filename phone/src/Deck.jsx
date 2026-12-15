import { useEffect, useState } from 'react'
import { Maximize, Minimize } from 'lucide-react'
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

/** The whole control panel. It only draws what it's given, so settings can preview it too. */
export default function Deck({ apps, connected, notice, send, children }) {
  const { look, spotify, whatsapp, system, stats, launcher, windows } = apps
  const { panels } = look
  const style = {
    '--accent': look.accent, '--icon': `${look.iconSize}px`,
    '--glass': look.glass / 100, '--glow': look.glow / 100,
  }
  return (
    <main className={`deck ${look.playerSide === 'left' ? 'mirrored' : ''}`} style={style}>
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
      {children}
      {!connected ? <p className="toast" role="status">Lost your Mac. Reconnecting…</p>
        : notice && <p className="toast" role="status">{notice}</p>}
    </main>
  )
}
