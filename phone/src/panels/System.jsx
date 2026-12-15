import { Camera, Lock, MonitorOff, Play, SkipBack, SkipForward, Volume2, VolumeX } from 'lucide-react'
import Slider from '../Slider'

const Button = ({ label, icon: Icon, ...props }) => (
  <button className="icon-button" aria-label={label} title={label} {...props}><Icon size={19} /></button>
)

export default function System({ state, showSystem, showMedia, send }) {
  const system = (action, value) => send('system', action, value)
  const media = (action) => send('media', action)
  return (
    <section className="glass mac" aria-label="Your Mac">
      {showSystem && (state.error || state.volume === null
        ? <p className="quiet">{state.error ?? 'This speaker or monitor doesn’t let your Mac change its volume.'}</p>
        : <div className="volume">
            <Button label="Mute" icon={state.muted ? VolumeX : Volume2} aria-pressed={state.muted} onClick={() => system('mute')} />
            <Slider label="Mac volume" value={state.volume ?? 0} max={100} valueText={(v) => `${v}%`} onCommit={(v) => system('volume', v)} />
          </div>)}
      <div className="buttons">
        {showMedia && <div className="group" role="group" aria-label="Media keys">
          <Button label="Previous in any app" icon={SkipBack} onClick={() => media('previous')} />
          <Button label="Play or pause any app" icon={Play} onClick={() => media('playpause')} />
          <Button label="Next in any app" icon={SkipForward} onClick={() => media('next')} />
        </div>}
        {showSystem && <div className="group">
          <Button label="Lock" icon={Lock} onClick={() => system('lock')} />
          <Button label="Screen off" icon={MonitorOff} onClick={() => system('sleep_display')} />
          <Button label="Screenshot" icon={Camera} onClick={() => system('screenshot')} />
        </div>}
      </div>
    </section>
  )
}
