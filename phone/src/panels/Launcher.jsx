import { useState } from 'react'
import Dialog from '../Dialog'

function Icon({ app }) {
  const [missing, setMissing] = useState(false)
  if (missing) return <span className="letter" aria-hidden>{app[0]}</span>
  return <img src={`/icons/${encodeURIComponent(app)}`} alt="" onError={() => setMissing(true)} />
}

/** Chrome's profiles and windows, or VS Code's windows. */
function Switcher({ app, openedAt, list, send, close }) {
  // Ignore an older list that arrived before this one was opened.
  const ready = list?.app === app && list.receivedAt >= openedAt
  const choose = (kind, item) => { send('windows', 'show', { kind, item }); close() }
  const group = (kind, title) => list[kind].length > 0 && <>
    <h2>{title}</h2>
    {list[kind].map((item) => <button key={item.position} className="choice" onClick={() => choose(kind, item)}>{item.title}</button>)}
  </>
  return (
    <Dialog title={app} close={close}>
      <button className="choice" onClick={() => { send('launcher', 'open', app); close() }}>Open {app}</button>
      {ready ? <>{group('profiles', 'Profiles')}{group('windows', 'Windows')}</> : <p className="quiet">Looking for windows…</p>}
    </Dialog>
  )
}

export default function Launcher({ state, windows, showNames, send }) {
  const [open, setOpen] = useState(null) // the app whose windows are showing
  const tap = (app) => {
    if (!state.switchable.includes(app)) { send('launcher', 'open', app); return }
    setOpen({ app, openedAt: Date.now() })
    send('windows', 'list', app)
  }
  return <>
    <nav className="apps" aria-label="Open on your Mac">
      {state.apps.map((app) => (
        <button key={app} aria-label={`Open ${app}`} onClick={() => tap(app)}>
          <Icon app={app} />{showNames && <span>{app}</span>}
        </button>
      ))}
    </nav>
    {open && <Switcher {...open} list={windows} send={send} close={() => setOpen(null)} />}
  </>
}
