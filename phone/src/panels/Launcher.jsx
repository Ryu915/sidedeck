import { useState } from 'react'

function Icon({ app }) {
  const [missing, setMissing] = useState(false)
  if (missing) return <span className="letter" aria-hidden>{app[0]}</span>
  return <img src={`/icons/${encodeURIComponent(app)}`} alt="" onError={() => setMissing(true)} />
}

export default function Launcher({ apps, showNames, send }) {
  return (
    <nav className="apps" aria-label="Open on your Mac">
      {apps.map((app) => (
        <button key={app} aria-label={`Open ${app}`} onClick={() => send('launcher', 'open', app)}>
          <Icon app={app} />{showNames && <span>{app}</span>}
        </button>
      ))}
    </nav>
  )
}
