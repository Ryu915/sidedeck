import { useEffect, useState } from 'react'
import Deck from './Deck'

// Made-up content, so the preview never shows real messages.
const SAMPLE = {
  spotify: { status: 'paused', title: 'Song title', artist: 'Artist', art: null, duration: 214000, position: 72000, shuffle: false, repeat: true },
  system: { volume: 60, muted: false, recording: false },
  stats: { cpu: 24, temperature: 48, memory: 61, disk: 54, battery: 88, charging: false, download: 820000, upload: 64000 },
  whatsapp: { unread: 2, messages: [
    { id: 1, sender: 'Sam', text: 'Are we still on for tonight?', time: Date.now() },
    { id: 2, sender: 'Alex', group: 'Weekend', text: 'Found a place with parking', time: Date.now() - 600000 },
  ] },
}

/** Shown in a frame on the settings page, which sends it each change. */
export default function Preview() {
  const [settings, setSettings] = useState(null)
  useEffect(() => {
    const receive = (event) => { if (event.origin === location.origin && event.data.accent) setSettings(event.data) }
    window.addEventListener('message', receive)
    window.parent.postMessage('preview-ready', location.origin)
    return () => window.removeEventListener('message', receive)
  }, [])
  if (!settings) return null
  const apps = { ...SAMPLE, look: settings, launcher: { apps: settings.apps, switchable: [] } }
  return <Deck apps={apps} connected send={() => {}} />
}
