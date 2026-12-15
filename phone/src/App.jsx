import { useRemote } from './useRemote'
import Spotify from './panels/Spotify'
import System from './panels/System'
import Media from './panels/Media'
import Stats from './panels/Stats'
import WhatsApp from './panels/WhatsApp'
import Launcher from './panels/Launcher'

export default function App() {
  const { paired, connected, apps, notice, send } = useRemote()

  if (!paired) {
    return (
      <main className="message">
        <h1>Pair this phone</h1>
        <p>Start Sidedeck on your Mac, then scan the code it shows with your camera.</p>
      </main>
    )
  }
  if (!Object.keys(apps).length) {
    return (
      <main className="message" role="status">
        <h1>Connecting to your Mac</h1>
        <p>Check that Sidedeck is running and both devices are on the same Wi-Fi.</p>
      </main>
    )
  }
  return (
    <main className="deck">
      {!connected && <p className="banner" role="status">Lost your Mac. Reconnecting…</p>}
      {/* "inert" blocks taps while there's nothing to send them to. */}
      <div className="panels" inert={!connected}>
        {apps.spotify && <Spotify state={apps.spotify} send={send} />}
        <div className="side">
          {apps.system && <System state={apps.system} send={send} />}
          {apps.media && <Media send={send} />}
          {apps.stats && <Stats state={apps.stats} />}
          {apps.whatsapp && <WhatsApp state={apps.whatsapp} send={send} />}
          {apps.launcher && <Launcher state={apps.launcher} send={send} />}
        </div>
      </div>
      {notice && <p className="toast" role="status">{notice}</p>}
    </main>
  )
}
