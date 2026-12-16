import { Camera, CircleDot, Lock, MonitorOff, Play, SkipBack, SkipForward, Square } from 'lucide-react'
import Volume from '../Volume'

const Button = ({ label, icon: Icon, ...props }) => (
  <button className="icon-button" aria-label={label} title={label} {...props}><Icon size={19} /></button>
)

export default function System({ state, showSystem, showMedia, showVolume, send }) {
  const { recording } = state
  const system = (action) => send('system', action)
  const media = (action) => send('media', action)
  return (
    <section className="glass mac" aria-label="Your Mac">
      <div className="buttons">
        {showMedia && <div className="group" role="group" aria-label="Media keys">
          <Button label="Previous in any app" icon={SkipBack} onClick={() => media('previous')} />
          <Button label="Play or pause any app" icon={Play} onClick={() => media('playpause')} />
          <Button label="Next in any app" icon={SkipForward} onClick={() => media('next')} />
        </div>}
        {showSystem && <div className="group">
          <Button label="Lock" icon={Lock} onClick={() => system('lock')} />
          <Button label="Screen off" icon={MonitorOff} onClick={() => system('sleep_display')} />
          <Button label={recording ? 'Stop recording' : 'Record screen'} icon={recording ? Square : CircleDot} aria-pressed={recording} onClick={() => system('record')} />
          <Button label="Screenshot" icon={Camera} onClick={() => system('screenshot')} />
        </div>}
      </div>
      {showVolume && <Volume state={state} send={send} />}
    </section>
  )
}
