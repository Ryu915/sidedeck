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
  desktops: { desktops: [
    { id: 1, key: 'a', display: 1, number: 1, current: true, apps: ['Google Chrome'], title: 'Inbox', name: '', picture: null },
    { id: 2, key: 'b', display: 1, number: 2, current: false, apps: ['Code', 'Terminal'], title: 'main.py', name: 'Work', picture: null },
    { id: 3, key: 'c', display: 1, number: 3, current: false, apps: ['Spotify'], title: '', name: 'Music', picture: null },
    { id: 4, key: 'd', display: 1, number: 4, current: false, apps: [], title: '', name: '', picture: null },
  ] },
  notes: { connected: true, open: null, notes: [
    { id: 'a', title: 'Shopping', edited: Date.now() },
    { id: 'b', title: 'Ideas for the weekend', edited: Date.now() - 900000 },
  ] },
}

/** Shown in a frame on the settings page, which sends it each change. */
export default function Preview() {
  const [view, setView] = useState(null) // { settings, screen }
  useEffect(() => {
    const receive = (event) => { if (event.origin === location.origin && event.data.settings) setView(event.data) }
    window.addEventListener('message', receive)
    window.parent.postMessage('preview-ready', location.origin)
    return () => window.removeEventListener('message', receive)
  }, [])
  if (!view) return null
  return <Deck apps={{ ...SAMPLE, look: view.settings }} shown={view.screen} connected send={() => {}} />
}
