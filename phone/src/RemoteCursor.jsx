import { useEffect, useRef } from 'react'

// React tracks an input's value itself, so use the browser's own setter, then
// send the event React listens for. Setting `input.value` alone would be ignored.
const setValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set
function slideTo(input, x) {
  const box = input.getBoundingClientRect()
  const ratio = Math.max(0, Math.min(1, (x - box.left) / box.width))
  setValue.call(input, Math.round(ratio * Number(input.max)))
  input.dispatchEvent(new Event('input', { bubbles: true }))
}

/** Draws the Mac's cursor on the phone, and turns its clicks into taps. */
export default function RemoteCursor({ connected, send }) {
  const dot = useRef(null)

  // The Mac needs to know how big this screen is, and when it's turned.
  useEffect(() => {
    if (!connected) return
    const report = () => send('cursor', 'size', { w: window.innerWidth, h: window.innerHeight })
    report()
    window.addEventListener('resize', report)
    return () => window.removeEventListener('resize', report)
  }, [connected, send])

  useEffect(() => {
    let x = 0
    let y = 0
    let hovered = null
    let pressed = null // the button or slider the mouse went down on

    const under = (selector) => document.elementFromPoint(x, y)?.closest(selector) ?? null
    const hover = (element) => {
      hovered?.classList.remove('hovered')
      element?.classList.add('hovered')
      hovered = element
    }
    const letGo = () => {
      if (pressed?.type === 'range') pressed.dispatchEvent(new PointerEvent('pointerup', { bubbles: true }))
      pressed = null
      dot.current.classList.remove('pressed')
    }

    function onCursor({ detail }) {
      if (detail.hidden) {
        letGo()
        hover(null)
        dot.current.hidden = true
      } else if ('x' in detail) {
        x = detail.x
        y = detail.y
        dot.current.hidden = false
        dot.current.style.transform = `translate(${x}px, ${y}px)`
        if (pressed?.type === 'range') slideTo(pressed, x)
        else hover(under('button'))
      } else if ('scroll' in detail) {
        under('.messages ul, .apps, .choices')?.scrollBy(0, detail.scroll)
      } else if (detail.pressed) {
        pressed = under('button, input[type=range], .backdrop')
        dot.current.classList.add('pressed')
        if (pressed?.type === 'range') slideTo(pressed, x)
      } else {
        // Like a real click, it counts only if you let go where you pressed.
        const target = pressed
        const same = target && target === under('button, input[type=range], .backdrop')
        letGo()
        if (same && target.type !== 'range') target.click()
      }
    }
    window.addEventListener('mac-cursor', onCursor)
    return () => window.removeEventListener('mac-cursor', onCursor)
  }, [])

  // If the Mac disappears mid-visit, don't leave its cursor behind.
  useEffect(() => { if (!connected) dot.current.hidden = true }, [connected])

  return <div ref={dot} className="remote-cursor" hidden aria-hidden />
}
