import { useEffect, useRef, useState } from 'react'
import { ArrowDown, ArrowLeft, ArrowRight, ArrowUp, Plus, Trash2, X } from 'lucide-react'
import './settings.css'

const PANELS = { apps: 'Quick apps', spotify: 'Spotify', whatsapp: 'WhatsApp notifications', system: 'Mac controls', media: 'Media keys', stats: 'Stats', notes: 'Notion', desktops: 'Desktops' }
const MAX_SCREENS = 10 // must match config.py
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

const PERMISSIONS = {
  accessibility: ['Accessibility', 'Lock, media keys, window and desktop switching, cursor, typing notes and unread count'],
  screen: ['Screen Recording', 'Screenshots, recordings and desktop pictures'],
  files: ['Full Disk Access', 'WhatsApp messages'],
}

/** A small live copy of the phone's screen, drawn at real size and scaled down. */
function LivePreview({ settings, screen }) {
  const frame = useRef(null)
  const show = () => frame.current?.contentWindow.postMessage({ settings, screen }, location.origin)
  useEffect(() => {
    show()
    window.addEventListener('message', show) // the frame says when it's ready
    return () => window.removeEventListener('message', show)
  })
  return <div className="preview"><iframe ref={frame} src="/preview" title="Phone preview" tabIndex={-1} inert /></div>
}

function Pairing() {
  const [byName, setByName] = useState(false)
  return <>
    <img className="qr" src={`/api/pairing.svg?by_name=${byName}`} alt="Pairing code to scan with your phone" />
    <p className="quiet">Scan with your phone, on the same Wi-Fi. Keep it private.</p>
    <label className="line"><input type="checkbox" checked={byName} onChange={(e) => setByName(e.target.checked)} />Use my Mac’s name, so it keeps working if the address changes</label>
  </>
}

function Permissions() {
  const [status, setStatus] = useState({})
  useEffect(() => {
    const check = () => fetch('/api/permissions').then((r) => r.json()).then(setStatus, () => {})
    check()
    const timer = setInterval(check, 3000)
    return () => clearInterval(timer)
  }, [])
  return <ul>{Object.entries(PERMISSIONS).map(([key, [name, use]]) => (
    <li key={key}><span>{name}<small>{use}</small></span>
      {status[key] ? <em>On</em> : <button className="text" onClick={() => fetch(`/api/permissions/${key}`, { method: 'PUT' })}>Turn on</button>}</li>))}</ul>
}

/** Connects the notes panel. The key is sent once, and never shown again. */
function Notion() {
  const [status, setStatus] = useState(null)
  const [key, setKey] = useState('')
  const [page, setPage] = useState('')
  const [message, setMessage] = useState('')
  useEffect(() => { fetch('/api/notion').then((r) => r.json()).then(setStatus, () => setMessage('Couldn’t check Notion.')) }, [])

  async function call(options) {
    setMessage('One moment…')
    try {
      const response = await fetch('/api/notion', { headers: { 'Content-Type': 'application/json' }, ...options })
      const body = await response.json()
      if (!response.ok) throw new Error(body.detail)
      setStatus(body)
      setKey('')
      setMessage('')
    } catch (error) { setMessage(error.message) }
  }
  const connect = (event) => { event.preventDefault(); call({ method: 'PUT', body: JSON.stringify({ key, page }) }) }

  if (status?.connected) return <>
    <p>Connected. Notes are kept in “{status.page}”.</p>
    <p className="quiet">Switch on the “Notion” panel for a screen to see them on your phone.</p>
    <div className="line"><button className="text" onClick={() => call({ method: 'DELETE' })}>Disconnect</button><span role="status">{message}</span></div>
  </>
  return (
    <form onSubmit={connect}>
      <ol className="steps">
        <li>In Notion, make a page to hold your notes, such as “Sidedeck”.</li>
        <li>At app.notion.com/developers/connections, choose New connection, with API token as the authentication method. The free plan is fine.</li>
        <li>In its Content access tab, give it that page.</li>
        <li>Copy its API token from the Configuration tab, and the page’s link from Share. Paste both here.</li>
      </ol>
      <input type="password" autoComplete="off" aria-label="API token" placeholder="API token" value={key} onChange={(e) => setKey(e.target.value)} />
      <input type="text" aria-label="Link to the page" placeholder="Link to the page" value={page} onChange={(e) => setPage(e.target.value)} />
      <div className="line"><button className="text" disabled={!key.trim() || !page.trim()}>Connect</button><span role="status">{message}</span></div>
    </form>
  )
}

/** Your own names for desktops. macOS has none, so they're kept in Sidedeck's settings. */
function DesktopNames({ names, change }) {
  const [desktops, setDesktops] = useState(null)
  const [message, setMessage] = useState('')
  const load = () => fetch('/api/desktops').then(async (response) => {
    const body = await response.json()
    if (!response.ok) throw new Error(body.detail)
    setDesktops(body)
    setMessage('')
  }).catch((error) => setMessage(error.message))
  useEffect(() => { load() }, [])
  return <>
    <p className="quiet">Shown on the Desktops panel. A name stays with its desktop when you rearrange them.</p>
    {desktops && <ul>{desktops.map((d) => (
      <li key={d.key} className="desktop-name">
        <b>{d.fullScreen ? '⤢' : d.number}</b>
        <input type="text" maxLength={24} aria-label={`Name for desktop ${d.number ?? d.apps[0]}`}
          placeholder={d.fullScreen ? (d.apps[0] ?? 'Full screen') : `Desktop ${d.number}`}
          value={names[d.key] ?? ''} onChange={(e) => change({ ...names, [d.key]: e.target.value })} />
        <small>{d.apps.join(', ') || 'Empty'}</small>
      </li>))}</ul>}
    <div className="line"><button className="text" onClick={load}>Refresh the list</button><span role="status">{message}</span></div>
  </>
}

/** Tabs to pick the screen you're changing, plus its name, place and removal. */
function Screens({ screens, screen, select, change }) {
  const [confirming, setConfirming] = useState(false)
  const index = screens.indexOf(screen)
  const pick = (id) => { setConfirming(false); select(id) }
  const move = (by) => {
    const next = screens.filter((s) => s !== screen)
    next.splice(index + by, 0, screen)
    change(next)
  }
  const add = () => {
    const fresh = {
      id: Array.from(crypto.getRandomValues(new Uint8Array(6)), (n) => n.toString(16).padStart(2, '0')).join(''),
      name: `Screen ${screens.length + 1}`, apps: [],
      panels: { ...Object.fromEntries(Object.keys(PANELS).map((key) => [key, false])), apps: true, spotify: true, system: true },
    }
    change([...screens, fresh])
    pick(fresh.id)
  }
  const remove = () => {
    change(screens.filter((s) => s !== screen))
    pick(screens[index ? index - 1 : 1].id)
  }
  return (
    <section className="screens">
      <h2>Screens</h2>
      <p className="quiet">Swipe between these on your phone. Each has its own quick apps and panels.</p>
      <div className="tabs">{screens.map((s) => (
        <button key={s.id} aria-pressed={s === screen} onClick={() => pick(s.id)}>{s.name || 'Screen'}</button>))}
        {screens.length < MAX_SCREENS && <button onClick={add}><Plus size={16} />Add screen</button>}</div>
      <div className="line">
        <input type="text" aria-label="Screen name" maxLength={30} value={screen.name}
          onChange={(e) => change(screens.map((s) => (s === screen ? { ...s, name: e.target.value } : s)))} />
        <button className="tool" aria-label="Move screen left" disabled={index === 0} onClick={() => move(-1)}><ArrowLeft size={18} /></button>
        <button className="tool" aria-label="Move screen right" disabled={index === screens.length - 1} onClick={() => move(1)}><ArrowRight size={18} /></button>
        {confirming ? <>
          <button className="text" onClick={remove}>Delete {screen.name || 'screen'}</button>
          <button className="text" onClick={() => setConfirming(false)}>Keep</button>
        </> : <button className="tool" aria-label="Delete screen" disabled={screens.length === 1} onClick={() => setConfirming(true)}><Trash2 size={18} /></button>}
      </div>
    </section>
  )
}

/** Opened on the Mac at /settings. Every change saves itself and shows on the phone. */
export default function Settings() {
  const [settings, setSettings] = useState(null)
  const [installed, setInstalled] = useState([])
  const [selected, setSelected] = useState('')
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

  const { screens } = settings
  const screen = screens.find((s) => s.id === selected) ?? screens[0]
  const { apps, panels } = screen
  const changeScreen = (part) => change({ screens: screens.map((s) => (s === screen ? { ...s, ...part } : s)) })
  const move = (index, by) => {
    const next = [...apps]
    const [app] = next.splice(index, 1)
    next.splice(index + by, 0, app)
    changeScreen({ apps: next })
  }
  const found = installed.filter((a) => !apps.includes(a) && a.toLowerCase().includes(search.trim().toLowerCase()))

  return (
    <main className="settings" style={{ '--accent': settings.accent }}>
      <header><h1>Sidedeck settings</h1><p role="status">{status}</p></header>
      <LivePreview settings={settings} screen={screen.id} />
      <Screens screens={screens} screen={screen} select={setSelected} change={(next) => change({ screens: next })} />
      <section>
        <h2>Quick apps on {screen.name || 'this screen'}</h2>
        <ol>{apps.map((app, i) => (
          <li key={app}><AppIcon name={app} /><span>{app}</span>
            <button aria-label={`Move ${app} up`} disabled={i === 0} onClick={() => move(i, -1)}><ArrowUp size={18} /></button>
            <button aria-label={`Move ${app} down`} disabled={i === apps.length - 1} onClick={() => move(i, 1)}><ArrowDown size={18} /></button>
            <button aria-label={`Remove ${app}`} onClick={() => changeScreen({ apps: apps.filter((a) => a !== app) })}><X size={18} /></button>
          </li>))}</ol>
        <input type="search" placeholder="Find an app to add" aria-label="Find an app to add" value={search} onChange={(e) => setSearch(e.target.value)} />
        <ul className="found">{found.map((app) => (
          <li key={app}><AppIcon name={app} /><span>{app}</span>
            <button aria-label={`Add ${app}`} onClick={() => changeScreen({ apps: [...apps, app] })}><Plus size={18} /></button></li>))}
          {!found.length && <li>No apps match</li>}</ul>
        <h2>Panels on {screen.name || 'this screen'}</h2>
        {Object.entries(PANELS).map(([key, label]) => (
          <label key={key} className="line"><input type="checkbox" checked={panels[key]}
            onChange={(e) => changeScreen({ panels: { ...panels, [key]: e.target.checked } })} />{label}</label>))}
      </section>
      <section>
        <h2>Glass on every screen</h2>
        {[['glass', 'Strength'], ['glow', 'Glow']].map(([key, label]) => (
          <label key={key} className="line">{label}<input type="range" min={0} max={100} value={settings[key]}
            onChange={(e) => change({ [key]: Number(e.target.value) })} /><output>{settings[key]}</output></label>))}
        <label className="line">Player side
          <select value={settings.playerSide} onChange={(e) => change({ playerSide: e.target.value })}>
            <option value="right">Right</option><option value="left">Left</option>
          </select></label>
        <h2>Icons</h2>
        <label className="line">Size<input type="range" min={28} max={72} value={settings.iconSize}
          onChange={(e) => change({ iconSize: Number(e.target.value) })} /><output>{settings.iconSize}</output></label>
        <label className="line"><input type="checkbox" checked={settings.showNames} onChange={(e) => change({ showNames: e.target.checked })} />Show app names</label>
        <h2>Notion panel</h2>
        <label className="line">Text size<input type="range" min={12} max={32} value={settings.noteSize}
          onChange={(e) => change({ noteSize: Number(e.target.value) })} /><output>{settings.noteSize}</output></label>
        <h2>WhatsApp panel</h2>
        <label className="line">Text size<input type="range" min={12} max={28} value={settings.messageSize}
          onChange={(e) => change({ messageSize: Number(e.target.value) })} /><output>{settings.messageSize}</output></label>
        <h2>Desktops panel</h2>
        <label className="line">Size<input type="range" min={100} max={320} step={10} value={settings.desktopSize}
          onChange={(e) => change({ desktopSize: Number(e.target.value) })} /><output>{settings.desktopSize}</output></label>
        <h2>Accent colour</h2>
        <div className="swatches">{Object.entries(ACCENTS).map(([name, colour]) => (
          <button key={name} aria-label={name} aria-pressed={settings.accent === colour} style={{ background: colour }} onClick={() => change({ accent: colour })} />))}
          <label>Custom<input type="color" value={settings.accent} onChange={(e) => change({ accent: e.target.value })} /></label></div>
        <h2>Spotify</h2>
        <label className="line"><input type="checkbox" checked={settings.restartOnAds} onChange={(e) => change({ restartOnAds: e.target.checked })} />Restart it when an ad plays, so it moves on to the next song</label>
        <h2>Phone screen</h2>
        <label className="line"><input type="checkbox" checked={settings.keepAwake} onChange={(e) => change({ keepAwake: e.target.checked })} />Keep it on while Sidedeck is open</label>
        <h2>Mac cursor</h2>
        <label className="line">Push past this edge to reach the phone
          <select value={settings.cursorEdge} onChange={(e) => change({ cursorEdge: e.target.value })}>
            <option value="right">Right</option><option value="left">Left</option><option value="off">Off</option>
          </select></label>
      </section>
      <section><h2>Notion</h2><Notion /></section>
      <section><h2>Desktop names</h2><DesktopNames names={settings.desktopNames ?? {}} change={(next) => change({ desktopNames: next })} /></section>
      <section><h2>Pair a phone</h2><Pairing /></section>
      <section><h2>Permissions</h2><Permissions /></section>
    </main>
  )
}
