import { useState } from 'react'

/** A slider that follows the Mac, except while your finger is on it. */
export default function Slider({ label, value, max, onCommit, valueText }) {
  const [dragging, setDragging] = useState(null)
  const shown = Math.min(dragging ?? value, max)
  const commit = () => {
    if (dragging === null) return
    onCommit(dragging)
    setDragging(null)
  }
  return (
    <input
      type="range" aria-label={label} aria-valuetext={valueText?.(shown)}
      min={0} max={max || 1} value={shown}
      style={{ '--fill': `${(shown / (max || 1)) * 100}%` }}
      onChange={(e) => setDragging(Number(e.target.value))}
      onPointerUp={commit} onKeyUp={commit} onBlur={commit}
    />
  )
}
