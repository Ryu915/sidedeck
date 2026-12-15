import { useEffect, useRef, useState } from 'react'
import { ArrowDown, ArrowUp, Plus, X } from 'lucide-react'
import './settings.css'

const PANELS = { whatsapp: 'WhatsApp notifications', system: 'Mac controls', media: 'Media keys', stats: 'Stats' }
const ACCENTS = { 'Electric blue': '#2bb3ff', Ice: '#a8e4ff', Mint: '#4df0c0', Amber: '#ffb347', White: '#ffffff' }

async function request(options) {
  const response = await fetch('/api/settings', options)
  const body = await response.json()
  if (!response.ok) throw new Error(body.detail)
  return body
}
const AppIcon = ({ name }) => (
  <img src={`/api/icon/${encodeURIComponent(name)}`} alt="" loading="lazy" onError={(e) => { e.target.style.visibility = 'hidden' }} />
)

/** Opened on the Mac at /settings. Every change saves itself and shows on the phone. */
export default function Settings() {
  const [settings, setSettings] = useState(null)
  const [installed, setInstalled] = useState([])
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const timer = useRef(0)

  useEffect(() => {
    request().then((data) => { setSettings(data.settings); setInstalled(data.installed) }, (e) => setStatus(e.message))
  }, [])

  function change(part) {
    const next = { ...settings, ...part }
    setSettings(next)
    setStatus('Saving…')
    // Wait for a short pause, so dragging a slider saves once.
    clearTimeout(timer.current)
    timer.current = setTimeout(() => {
      request({ method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(next) })
        .then(() => setStatus('Saved'), (e) => setStatus(`Not saved: ${e.message}`))
    }, 300)
  }

  if (!settings) return <main className="settings"><p role="status">{status || 'Loading…'}</p></main>

  const { apps, panels } = settings
  const move = (index, by) => {
    const next = [...apps]
    const [app] = next.splice(index, 1)
    next.splice(index + by, 0, app)
    change({ apps: next })
  }
  const found = installed.filter((a) => !apps.includes(a) && a.toLowerCase().includes(search.trim().toLowerCase()))

  return (
    <main className="settings">
      <header><h1>Sidedeck settings</h1><p role="status">{status}</p></header>
      <section>
        <h2>Quick apps</h2>
        <ol>{apps.map((app, i) => (
          <li key={app}><AppIcon name={app} /><span>{app}</span>
            <button aria-label={`Move ${app} up`} disabled={i === 0} onClick={() => move(i, -1)}><ArrowUp size={18} /></button>
            <button aria-label={`Move ${app} down`} disabled={i === apps.length - 1} onClick={() => move(i, 1)}><ArrowDown size={18} /></button>
            <button aria-label={`Remove ${app}`} onClick={() => change({ apps: apps.filter((a) => a !== app) })}><X size={18} /></button>
          </li>))}</ol>
        <input type="search" placeholder="Find an app to add" aria-label="Find an app to add" value={search} onChange={(e) => setSearch(e.target.value)} />
        <ul className="found">{found.map((app) => (
          <li key={app}><AppIcon name={app} /><span>{app}</span>
            <button aria-label={`Add ${app}`} onClick={() => change({ apps: [...apps, app] })}><Plus size={18} /></button></li>))}
          {!found.length && <li>No apps match</li>}</ul>
      </section>
      <section>
        <h2>Icons</h2>
        <label className="line">Size<input type="range" min={28} max={72} value={settings.iconSize}
          onChange={(e) => change({ iconSize: Number(e.target.value) })} /><output>{settings.iconSize}</output></label>
        <label className="line"><input type="checkbox" checked={settings.showNames} onChange={(e) => change({ showNames: e.target.checked })} />Show app names</label>
        <h2>Accent colour</h2>
        <div className="swatches">{Object.entries(ACCENTS).map(([name, colour]) => (
          <button key={name} aria-label={name} aria-pressed={settings.accent === colour} style={{ background: colour }} onClick={() => change({ accent: colour })} />))}
          <label>Custom<input type="color" value={settings.accent} onChange={(e) => change({ accent: e.target.value })} /></label></div>
        <h2>Mac cursor</h2>
        <label className="line">Push past this edge to reach the phone
          <select value={settings.cursorEdge} onChange={(e) => change({ cursorEdge: e.target.value })}>
            <option value="right">Right</option><option value="left">Left</option><option value="off">Off</option>
          </select></label>
        <h2>Panels</h2>
        {Object.entries(PANELS).map(([key, label]) => (
          <label key={key} className="line"><input type="checkbox" checked={panels[key]}
            onChange={(e) => change({ panels: { ...panels, [key]: e.target.checked } })} />{label}</label>))}
      </section>
    </main>
  )
}
