import { useEffect, useState } from 'react'
import { Music2, Pause, Play, Repeat, RotateCw, Shuffle, SkipBack, SkipForward } from 'lucide-react'
import Slider from '../Slider'
import Volume from '../Volume'

const clock = (ms) => {
  const seconds = Math.floor(ms / 1000)
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`
}

/** The Mac reports once a second. In between, work out where the song should be. */
function usePosition({ status, position = 0, duration = 0, receivedAt }) {
  const [now, setNow] = useState(Date.now)
  useEffect(() => {
    if (status !== 'playing') return
    const timer = setInterval(() => setNow(Date.now()), 250)
    return () => clearInterval(timer)
  }, [status])
  const elapsed = status === 'playing' ? Math.max(0, now - receivedAt) : 0
  return Math.min(position + elapsed, duration)
}

export default function Spotify({ state, system, send }) {
  const position = usePosition(state)
  const tap = (action, value) => send('spotify', action, value)
  const playing = state.status === 'playing'

  if (!state.title) {
    const closed = state.status === 'closed'
    return (
      <section className="glass player idle" aria-label="Spotify">
        <h1>{state.error ? 'Spotify needs attention' : closed ? 'Spotify is closed' : 'Nothing playing'}</h1>
        <p className="quiet">{state.error ?? 'Start something on your Mac, or carry on from here.'}</p>
        {!state.error && <button className="wide" onClick={() => tap('playpause')}>{closed ? 'Open and play' : 'Play'}</button>}
        <Volume state={system} send={send} />
      </section>
    )
  }
  return (
    <section className="glass player" aria-label="Spotify">
      <div className="now">
        <div className="cover">{state.art ? <img src={state.art} alt="" /> : <Music2 size={40} aria-hidden />}</div>
        <div className="song">
          <h1>{state.title}</h1>
          <p>{state.restarting ? 'Restarting Spotify…' : state.isAd ? 'Advertisement' : state.artist}</p>
        </div>
        <button className="icon-button restart" aria-label="Restart Spotify" disabled={state.restarting} onClick={() => tap('restart')}>
          <RotateCw size={18} /></button>
      </div>
      <div className="seek">
        <Slider label="Position" value={position} max={state.duration} valueText={clock} onCommit={(ms) => tap('seek', ms)} />
        <div className="times"><span>{clock(position)}</span><span>{clock(state.duration)}</span></div>
      </div>
      <div className="transport">
        <button aria-label="Shuffle" aria-pressed={state.shuffle} onClick={() => tap('shuffle')}><Shuffle size={19} /></button>
        <button aria-label="Previous" onClick={() => tap('previous')}><SkipBack size={25} fill="currentColor" /></button>
        <button className="play" aria-label={playing ? 'Pause' : 'Play'} onClick={() => tap('playpause')}>
          {playing ? <Pause size={27} fill="currentColor" /> : <Play size={27} fill="currentColor" />}</button>
        <button aria-label="Next" onClick={() => tap('next')}><SkipForward size={25} fill="currentColor" /></button>
        <button aria-label="Repeat" aria-pressed={state.repeat} onClick={() => tap('repeat')}><Repeat size={19} /></button>
      </div>
      <Volume state={system} send={send} />
    </section>
  )
}
