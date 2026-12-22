import { useEffect, useRef, useState } from 'react'

const CHECK_EVERY = 5000 // shorter than any phone's screen timeout

/** Stops the phone's screen from turning off while Sidedeck is open.
 *
 * Browsers have a proper way to ask for this, the Wake Lock API, but only on
 * secure (HTTPS) pages. Sidedeck uses plain HTTP, so there it plays a silent black
 * video behind everything instead: phones keep the screen on during video.
 *
 * Either can stop without warning: the lock when the phone takes it back, the video
 * when it can't reach the Mac, for example while Sidedeck restarts. So the video is
 * kept in the phone's memory, and a check every few seconds starts whichever stopped. */
export default function KeepAwake() {
  const video = useRef(null)
  const [needsVideo, setNeedsVideo] = useState(!navigator.wakeLock)
  const [src, setSrc] = useState(null)

  // Download the video once and keep it, so looping never goes back to the Mac.
  useEffect(() => {
    if (!needsVideo) return
    let url = null
    let stopped = false
    let retry
    const load = () => fetch('/awake.webm')
      .then((response) => (response.ok ? response.blob() : Promise.reject()))
      .then((blob) => {
        if (stopped) return
        url = URL.createObjectURL(blob)
        setSrc(url)
      })
      .catch(() => { if (!stopped) retry = setTimeout(load, CHECK_EVERY) }) // the Mac may be restarting
    load()
    return () => {
      stopped = true
      clearTimeout(retry)
      if (url) URL.revokeObjectURL(url)
    }
  }, [needsVideo])

  useEffect(() => {
    let lock = null
    let stopped = false
    async function stayAwake() {
      if (document.hidden) return
      if (needsVideo) {
        const player = video.current
        if (!player || !player.paused) return
        if (player.error) player.load() // start over after a failed load
        player.play().catch(() => {}) // may need a tap first; see below
        return
      }
      if (lock && !lock.released) return
      try {
        lock = await navigator.wakeLock.request('screen')
        if (stopped) lock.release()
      } catch {
        setNeedsVideo(true) // refused, for example by battery saver
      }
    }
    stayAwake()
    const timer = setInterval(stayAwake, CHECK_EVERY)
    // Both stop when you leave the page, so start again on return or on a tap.
    document.addEventListener('visibilitychange', stayAwake)
    if (needsVideo) document.addEventListener('pointerdown', stayAwake)
    return () => {
      stopped = true
      clearInterval(timer)
      lock?.release()
      document.removeEventListener('visibilitychange', stayAwake)
      document.removeEventListener('pointerdown', stayAwake)
    }
  }, [needsVideo, src])

  return needsVideo && src && <video ref={video} className="awake" src={src} muted loop playsInline autoPlay disablePictureInPicture aria-hidden tabIndex={-1} />
}
