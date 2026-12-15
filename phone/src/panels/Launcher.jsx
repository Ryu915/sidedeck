import { useState } from 'react'

function Icon({ app }) {
  const [missing, setMissing] = useState(false)
  if (missing) return <span className="letter" aria-hidden>{app[0]}</span>
  return <img src={`/icons/${encodeURIComponent(app)}`} alt="" onError={() => setMissing(true)} />
}

export default function Launcher({ state, send }) {
  return (
    <section aria-label="Open on your Mac">
      <h2>Open on your Mac</h2>
      <div className="apps">
        {state.apps.map((app) => (
          <button key={app} onClick={() => send('launcher', 'open', app)}><Icon app={app} />{app}</button>
        ))}
      </div>
    </section>
  )
}
