import { useEffect } from 'react'
import { createPortal } from 'react-dom'
import { X } from 'lucide-react'

/** A panel that opens over everything else.
 *
 * Each glass panel is its own layer, so a pop-up inside one can end up behind its
 * neighbours. createPortal puts the pop-up at the end of the page instead. */
export default function Dialog({ title, close, actions, children }) {
  useEffect(() => {
    const onKey = (event) => { if (event.key === 'Escape') close() }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [close])
  return createPortal(<>
    <div className="backdrop" onClick={close} />
    <div className="glass dialog" role="dialog" aria-modal="true" aria-label={title}>
      <header><strong>{title}</strong>{actions}
        <button className="icon-button" aria-label="Close" onClick={close}><X size={19} /></button></header>
      <div className="dialog-body">{children}</div>
    </div>
  </>, document.querySelector('.deck'))
}
