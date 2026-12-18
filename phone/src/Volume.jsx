import { Volume2, VolumeX } from 'lucide-react'
import Slider from './Slider'

/** The Mac's main volume. It's in the player, or with the Mac controls on a screen without one. */
export default function Volume({ state, send }) {
  if (!state) return null
  if (state.error || state.volume === null) {
    return <p className="quiet">{state.error ?? 'This speaker or monitor doesn’t let your Mac change its volume.'}</p>
  }
  return (
    <div className="volume">
      <button className="icon-button" aria-label="Mute" aria-pressed={state.muted} onClick={() => send('system', 'mute')}>
        {state.muted ? <VolumeX size={20} /> : <Volume2 size={20} />}</button>
      <Slider label="Mac volume" value={state.volume} max={100} valueText={(v) => `${v}%`} onCommit={(v) => send('system', 'volume', v)} />
    </div>
  )
}
