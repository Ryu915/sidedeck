import { useState } from 'react'

const clock = (time) => new Date(time).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })

function Message({ message }) {
  const [open, setOpen] = useState(false) // long messages show two lines until tapped
  return (
    <li>
      <button className="message-row" aria-expanded={open} onClick={() => setOpen(!open)}>
        <strong>{message.sender}{message.group && <span>{message.group}</span>}</strong>
        <time>{clock(message.time)}</time>
        <p>{message.text}</p>
      </button>
    </li>
  )
}

export default function WhatsApp({ state, send }) {
  const { messages = [], unread, needsAccess } = state
  return (
    <section className="glass messages" aria-label="WhatsApp notifications">
      <h2>WhatsApp{unread > 0 && <span className="badge">{unread}</span>}
        {messages.length > 0 && <button className="clear" onClick={() => send('whatsapp', 'clear')}>Clear</button>}</h2>
      {needsAccess ? <p className="quiet">To see messages, give Sidedeck Full Disk Access on your Mac, then restart it.</p>
        : messages.length ? <ul>{messages.map((m) => <Message key={m.id} message={m} />)}</ul>
        : <p className="quiet">No new messages</p>}
    </section>
  )
}
