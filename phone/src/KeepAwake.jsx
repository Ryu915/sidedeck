import { useEffect, useRef, useState } from 'react'

/** Stops the phone's screen from turning off while Sidedeck is open.
 *
 * Browsers have a proper way to ask for this, the Wake Lock API, but only on
 * secure (HTTPS) pages. Sidedeck uses plain HTTP, so there it plays a silent black
 * video behind everything instead: phones keep the screen on during video. */
export default function KeepAwake() {
  const video = useRef(null)
  const [needsVideo, setNeedsVideo] = useState(!navigator.wakeLock)

  useEffect(() => {
    let lock = null
    let stopped = false
    async function stayAwake() {
      if (document.hidden) return
      if (needsVideo) {
        video.current?.play().catch(() => {}) // may need a tap first; see below
        return
      }
      try {
        lock = await navigator.wakeLock.request('screen')
        if (stopped) lock.release()
      } catch {
        setNeedsVideo(true) // refused, for example by battery saver
      }
    }
    stayAwake()
    // Both stop when you leave the page, so start again on return or on a tap.
    document.addEventListener('visibilitychange', stayAwake)
    if (needsVideo) document.addEventListener('pointerdown', stayAwake)
    return () => {
      stopped = true
      lock?.release()
      document.removeEventListener('visibilitychange', stayAwake)
      document.removeEventListener('pointerdown', stayAwake)
    }
  }, [needsVideo])

  return needsVideo && <video ref={video} className="awake" src="/awake.webm" muted loop playsInline disablePictureInPicture aria-hidden tabIndex={-1} />
}
