import { Camera, Lock, MonitorOff, Volume2, VolumeX } from 'lucide-react'
import Slider from '../Slider'

export default function System({ state, send }) {
  const tap = (action, value) => send('system', action, value)
  return (
    <section aria-label="Your Mac">
      <h2>Your Mac</h2>
      {state.error ? <p className="quiet">{state.error}</p>
        : state.volume === null ? <p className="quiet">This speaker or monitor doesn’t let your Mac change its volume.</p> : (
          <div className="volume main-volume">
            <button aria-label="Mute" aria-pressed={state.muted} onClick={() => tap('mute')}>
              {state.muted ? <VolumeX size={24} /> : <Volume2 size={24} />}</button>
            <Slider label="Mac volume" value={state.volume ?? 0} max={100} valueText={(v) => `${v}%`} onCommit={(v) => tap('volume', v)} />
          </div>
        )}
      <div className="row">
        <button onClick={() => tap('lock')}><Lock size={20} />Lock</button>
        <button onClick={() => tap('sleep_display')}><MonitorOff size={20} />Screen off</button>
        <button onClick={() => tap('screenshot')}><Camera size={20} />Screenshot</button>
      </div>
    </section>
  )
}
