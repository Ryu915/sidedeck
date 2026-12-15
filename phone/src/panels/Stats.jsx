// 1500000 bytes per second becomes "1.5 MB/s"
const speed = (bytes) =>
  bytes >= 1e6 ? `${(bytes / 1e6).toFixed(1)} MB/s` : `${Math.round(bytes / 1e3)} KB/s`

function Meter({ label, value, note }) {
  return (
    <div className="stat">
      <span>{label}</span>
      <strong>{value}%</strong>
      <div className="bar" aria-hidden><i style={{ width: `${value}%` }} /></div>
      {note && <small>{note}</small>}
    </div>
  )
}

export default function Stats({ state }) {
  return (
    <section aria-label="Mac stats">
      <h2>Stats<span className="net">↓ {speed(state.download)}&ensp;↑ {speed(state.upload)}</span></h2>
      <div className="stats">
        <Meter label="CPU" value={state.cpu} />
        <Meter label="Memory" value={state.memory} />
        <Meter label="Storage" value={state.disk} />
        {state.battery !== null && <Meter label="Battery" value={state.battery} note={state.charging && 'Plugged in'} />}
      </div>
    </section>
  )
}
