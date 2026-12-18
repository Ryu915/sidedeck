import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { ArrowLeft, ExternalLink, Keyboard, KeyboardOff, Plus } from 'lucide-react'
import { pressKey } from '../macKeys'

const USE_MAC = 'sidedeck.macKeyboard'
const RENEW = 2000 // the Mac takes its keyboard back unless asked again; see LEASE in keyboard.py

const when = (time) => {
  const date = new Date(time)
  const today = date.toDateString() === new Date().toDateString()
  return today ? date.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
    : date.toLocaleDateString([], { day: 'numeric', month: 'short' })
}
const STATUS = { saved: 'Saved in Notion', saving: 'Saving…', waiting: 'Saved on your Mac' }

/** Scrolls the box so the caret is in sight. Typing from the Mac doesn't do it by itself.
 *
 * A hidden copy of the box, holding the text up to the caret, shows how far down the caret is. */
const MIRRORED = ['boxSizing', 'width', 'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft', 'borderTopWidth',
  'borderRightWidth', 'borderBottomWidth', 'borderLeftWidth', 'fontFamily', 'fontSize', 'fontWeight', 'fontStyle',
  'lineHeight', 'letterSpacing', 'wordSpacing', 'textIndent', 'tabSize']
function showCaret(box) {
  const style = getComputedStyle(box)
  const mirror = document.createElement('div')
  for (const name of MIRRORED) mirror.style[name] = style[name]
  Object.assign(mirror.style, { position: 'absolute', top: '0', left: '-9999px', visibility: 'hidden',
    height: 'auto', whiteSpace: 'pre-wrap', overflowWrap: 'break-word', borderStyle: 'solid' })
  const at = box.selectionDirection === 'backward' ? box.selectionStart : box.selectionEnd
  mirror.textContent = box.value.slice(0, at)
  const mark = mirror.appendChild(document.createElement('span'))
  mark.textContent = '\u200b'
  document.body.append(mirror)
  // The marker is only as tall as the letters, so widen it to the whole line.
  const line = parseFloat(style.lineHeight) || mark.offsetHeight
  const top = mark.offsetTop - (line - mark.offsetHeight) / 2
  mirror.remove()
  const above = parseFloat(style.paddingTop) || 0
  const below = parseFloat(style.paddingBottom) || 0
  if (top - above < box.scrollTop) box.scrollTop = top - above
  else if (top + line + below > box.scrollTop + box.clientHeight) box.scrollTop = top + line + below - box.clientHeight
}

// The first line of a note is its title.
const titleOf = (text) => text.split('\n', 1)[0].trim() || 'Untitled'

let lastEdit = 0
const editId = () => `${Date.now().toString(36)}-${++lastEdit}`

/** One note. The phone holds the text while you type, and sends it to the Mac as it changes. */
function Editor({ note, active, macReady, focusNow, send }) {
  const box = useRef(null)
  const [text, setText] = useState(note.text)
  const [typing, setTyping] = useState(false)
  const [useMac, setUseMac] = useState(() => localStorage.getItem(USE_MAC) !== 'off')
  const live = useRef({ text: note.text, unsent: false, waiting: null, timer: 0 }).current
  const mac = useMac && macReady

  const flush = () => {
    clearTimeout(live.timer)
    live.timer = 0
    live.unsent = false
    live.waiting = editId()
    send('notes', 'edit', { id: note.id, text: live.text, edit: live.waiting })
  }
  const change = (value) => {
    live.text = value
    live.unsent = true
    setText(value)
    live.timer ||= setTimeout(flush, 200)
  }

  // Take the Mac's copy, such as a change made in Notion, unless newer typing is on its way there.
  const caret = useRef(null)
  useEffect(() => {
    if (live.waiting && note.edit === live.waiting) live.waiting = null
    if (live.unsent || live.waiting || note.text === live.text) return
    caret.current = [box.current.selectionStart, box.current.selectionEnd]
    live.text = note.text
    setText(note.text)
  }, [note, live])
  useLayoutEffect(() => {
    if (caret.current) box.current.setSelectionRange(...caret.current)
    caret.current = null
  }, [text])

  // Anything sent just before the connection dropped may not have arrived, so send it again.
  const latest = useRef(null)
  latest.current = flush
  useEffect(() => { if (active && live.waiting) latest.current() }, [active, live])
  useEffect(() => () => { if (live.unsent) latest.current() }, [live])

  useEffect(() => {
    if (!focusNow) return
    box.current.focus()
    box.current.setSelectionRange(live.text.length, live.text.length)
    showCaret(box.current)
  }, [focusNow, live])

  // Leaving the screen, the page or the connection ends typing.
  useEffect(() => { if (!active) { box.current.blur(); setTyping(false) } }, [active])
  useEffect(() => {
    const onHide = () => { if (document.hidden) box.current.blur() }
    document.addEventListener('visibilitychange', onHide)
    return () => document.removeEventListener('visibilitychange', onHide)
  }, [])

  const borrowing = typing && mac && active
  useEffect(() => {
    if (!borrowing) return
    const ask = () => {
      if (document.activeElement === box.current) send('keyboard', 'typing', true)
      else setTyping(false)
    }
    const onKey = ({ detail }) => {
      if (detail.key === 'stop') box.current.blur()
      else {
        pressKey(box.current, detail, (copied) => send('keyboard', 'copied', copied))
        showCaret(box.current)
      }
    }
    ask()
    const timer = setInterval(ask, RENEW)
    window.addEventListener('mac-key', onKey)
    return () => {
      clearInterval(timer)
      window.removeEventListener('mac-key', onKey)
      send('keyboard', 'typing', false)
    }
  }, [borrowing, send])

  const switchKeyboard = () => {
    localStorage.setItem(USE_MAC, useMac ? 'off' : 'on')
    box.current.blur() // the phone's keyboard only appears or hides on a new focus
    setUseMac(!useMac)
  }
  return <>
    <header>
      <button className="icon-button" aria-label="All notes" onClick={() => { if (live.unsent) flush(); send('notes', 'close') }}><ArrowLeft size={19} /></button>
      <div className="note-head">
        <strong>{titleOf(text)}</strong>
        <p className="quiet" role="status">{note.readOnly ? 'Read only. Edit it in Notion' : borrowing ? 'Mac keyboard on. Esc to stop' : STATUS[note.status]}</p>
      </div>
      {!note.readOnly && macReady && <button className="icon-button" aria-pressed={useMac} aria-label="Use the Mac’s keyboard" onClick={switchKeyboard}>
        {useMac ? <Keyboard size={19} /> : <KeyboardOff size={19} />}</button>}
      {note.inNotion && <button className="icon-button" aria-label="Open in Notion on your Mac" onClick={() => send('notes', 'reveal')}><ExternalLink size={18} /></button>}
    </header>
    <textarea ref={box} className={borrowing ? 'borrowing' : ''} aria-label="Note" value={text} readOnly={note.readOnly}
      placeholder="Title, then your note" inputMode={mac ? 'none' : 'text'} spellCheck={false}
      onChange={(e) => change(e.target.value)} onFocus={() => setTyping(!note.readOnly)} onBlur={() => setTyping(false)} />
  </>
}

/** Your notes in Notion. Tap one to read it, then tap its text to type with the Mac's keyboard. */
export default function Notes({ state, keyboard, active, send }) {
  const { connected, loading, error, notes = [], open } = state
  const [opening, setOpening] = useState(null) // the id just tapped, or "new"
  const openId = open?.id
  // A new note is ready to type in. An old one waits for a tap, so reading never takes the keyboard.
  const [fresh, setFresh] = useState(null)
  useEffect(() => {
    if (openId && opening === 'new') setFresh(openId)
    setOpening(null)
  // eslint-disable-next-line react-hooks/exhaustive-deps -- only when a note opens or closes
  }, [openId])
  useEffect(() => {
    if (!opening) return
    const timer = setTimeout(() => setOpening(null), 8000) // it failed, and the toast says why
    return () => clearTimeout(timer)
  }, [opening])
  const add = () => { setOpening('new'); send('notes', 'new') }

  if (open) return (
    <section className="glass notes editing" aria-label="Note">
      <Editor key={openId} note={open} active={active} macReady={Boolean(keyboard?.ready)} focusNow={active && fresh === openId} send={send} />
    </section>
  )
  return (
    <section className="glass notes" aria-label="Notion">
      <header><h2>Notion</h2>
        {connected && <button className="icon-button" aria-label="New note" disabled={Boolean(opening)} onClick={add}><Plus size={21} /></button>}</header>
      {!connected ? <p className="quiet">To keep notes here, connect Notion in Sidedeck on your Mac.</p> : <>
        {error && <p className="quiet">{error}</p>}
        {notes.length ? <ul>{notes.map((n) => (
          <li key={n.id}><button className="note-row" disabled={Boolean(opening)} onClick={() => { setOpening(n.id); send('notes', 'open', n.id) }}>
            <strong>{n.title || 'Untitled'}</strong>
            <time>{opening === n.id ? 'Opening…' : n.waiting ? 'Not in Notion yet' : when(n.edited)}</time>
          </button></li>))}</ul>
          : !error && <p className="quiet">{loading ? 'Loading…' : 'No notes yet. Tap + to write one.'}</p>}
      </>}
    </section>
  )
}
