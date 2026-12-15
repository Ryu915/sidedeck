// 1500000 bytes per second becomes "1.5 MB/s"
const speed = (bytes) =>
  bytes >= 1e6 ? `${(bytes / 1e6).toFixed(1)} MB/s` : `${Math.round(bytes / 1e3)} KB/s`

const Meter = ({ label, value }) => (
  <div className="stat">
    <span>{label}</span><strong>{value}%</strong>
    <div className="bar" aria-hidden><i style={{ width: `${value}%` }} /></div>
  </div>
)

export default function Stats({ state }) {
  return (
    <section className="glass stats" aria-label="Mac stats">
      <Meter label="CPU" value={state.cpu} />
      <Meter label="Memory" value={state.memory} />
      <Meter label="Storage" value={state.disk} />
      {state.battery !== null && <Meter label={state.charging ? 'Charging' : 'Battery'} value={state.battery} />}
      <div className="stat net" aria-label="Network speed"><span>↓ {speed(state.download)}</span><span>↑ {speed(state.upload)}</span></div>
    </section>
  )
}
