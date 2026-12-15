import { SkipBack, SkipForward, StepForward } from 'lucide-react'

export default function Media({ send }) {
  const tap = (action) => send('media', action)
  return (
    <section aria-label="Media keys">
      <h2>Other media</h2>
      <div className="row">
        <button onClick={() => tap('previous')}><SkipBack size={20} />Previous</button>
        <button onClick={() => tap('playpause')}><StepForward size={20} />Play or pause</button>
        <button onClick={() => tap('next')}><SkipForward size={20} />Next</button>
      </div>
    </section>
  )
}
