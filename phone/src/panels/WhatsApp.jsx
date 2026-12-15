export default function WhatsApp({ state, send }) {
  const { chats, unread } = state
  if (!chats.length && !unread) return null
  return (
    <section aria-label="WhatsApp">
      <h2>WhatsApp{unread > 0 && <span className="badge">{unread} unread</span>}</h2>
      <div className="chats">
        {chats.map((name) => (
          <button key={name} onClick={() => send('whatsapp', 'open_chat', name)}>{name}</button>
        ))}
      </div>
    </section>
  )
}
