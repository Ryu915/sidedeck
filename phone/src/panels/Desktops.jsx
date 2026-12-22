import { Fragment, useEffect, useRef, useState } from 'react'
import { Maximize2 } from 'lucide-react'
import { getToken } from '../useRemote'

/** Fetches a desktop's picture. The token goes in a header, which an <img> can't send. */
function usePicture(id, version) {
  const [src, setSrc] = useState(null)
  const shown = useRef(null)
  useEffect(() => {
    if (!version) return
    let cancelled = false
    fetch(`/desktops/${id}.jpg?v=${version}`, { headers: { Authorization: `Bearer ${getToken()}` } })
      .then((response) => (response.ok ? response.blob() : null))
      .then((blob) => {
        if (!blob || cancelled) return
        // Keep the old picture up until the new one is ready, so it never flickers.
        if (shown.current) URL.revokeObjectURL(shown.current)
        shown.current = URL.createObjectURL(blob)
        setSrc(shown.current)
      }, () => {})
    return () => { cancelled = true }
  }, [id, version])
  useEffect(() => () => { if (shown.current) URL.revokeObjectURL(shown.current) }, [])
  return version ? src : null
}

function Desktop({ desktop, send }) {
  const src = usePicture(desktop.id, desktop.picture)
  const apps = desktop.apps.join(', ')
  const name = desktop.name || (desktop.fullScreen ? desktop.apps[0] ?? 'Full screen' : apps) || 'Empty'
  const detail = desktop.name ? apps : desktop.title
  const label = desktop.fullScreen ? `Full screen: ${name}` : `Desktop ${desktop.number}: ${name}`
  return (
    <li>
      <button className="desktop" aria-current={desktop.current} aria-label={label} onClick={() => send('desktops', 'go', desktop.id)}>
        <span className="shot">{src ? <img src={src} alt="" /> : <span className="quiet">{desktop.apps.length ? '' : 'Empty'}</span>}</span>
        <span className="caption">
          <b>{desktop.fullScreen ? <Maximize2 size={12} aria-hidden /> : desktop.number}</b>
          <span className="name">{name}</span>
        </span>
        {detail && <small>{detail}</small>}
      </button>
    </li>
  )
}

export default function Desktops({ state, send }) {
  const { desktops = [], needsScreenRecording, error } = state
  const many = new Set(desktops.map((d) => d.display)).size > 1
  return (
    <section className="glass desktops" aria-label="Desktops">
      <h2>Desktops</h2>
      {error ? <p className="quiet">{error}</p> : <>
        {needsScreenRecording && <p className="quiet">For pictures, allow Screen Recording for Sidedeck on your Mac.</p>}
        <ul>{desktops.map((d, i) => (
          <Fragment key={d.id}>
            {many && d.display !== desktops[i - 1]?.display && <li className="display">Display {d.display}</li>}
            <Desktop desktop={d} send={send} />
          </Fragment>))}</ul>
      </>}
    </section>
  )
}
