import { useState } from 'react'
import { Ellipsis, X } from 'lucide-react'
import Dialog from '../Dialog'

const clock = (time) => new Date(time).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })

export default function WhatsApp({ state, send }) {
  const { messages = [], unread, needsAccess } = state
  // Keep the message itself, so it stays open even if it's cleared on the Mac.
  const [reading, setReading] = useState(null)
  const dismiss = (message) => send('whatsapp', 'dismiss', message.id)

  return (
    <section className="glass messages" aria-label="WhatsApp notifications">
      <h2>WhatsApp{unread > 0 && <span className="badge">{unread}</span>}
        {messages.length > 0 && <button className="clear" onClick={() => send('whatsapp', 'clear')}>Clear all</button>}</h2>
      {needsAccess ? <p className="quiet">To see messages, give Sidedeck Full Disk Access on your Mac, then restart it.</p>
        : messages.length ? (
          <ul>{messages.map((m) => (
            <li key={m.id}>
              <button className="message-row" onClick={() => setReading(m)}>
                <strong>{m.sender}{m.group && <span>{m.group}</span>}</strong>
                <time>{clock(m.time)}</time>
                <p>{m.text}</p>
              </button>
              <button className="icon-button more" aria-label={`Read the whole message from ${m.sender}`} onClick={() => setReading(m)}><Ellipsis size={19} /></button>
              <button className="icon-button dismiss" aria-label={`Clear message from ${m.sender}`} onClick={() => dismiss(m)}><X size={17} /></button>
            </li>))}</ul>
        ) : <p className="quiet">No new messages</p>}
      {reading && (
        <Dialog title={reading.group ? `${reading.sender}, ${reading.group}` : reading.sender} close={() => setReading(null)}
          actions={<button className="text-button" onClick={() => { dismiss(reading); setReading(null) }}>Clear</button>}>
          <time>{clock(reading.time)}</time>
          <p className="full-text">{reading.text}</p>
        </Dialog>
      )}
    </section>
  )
}
