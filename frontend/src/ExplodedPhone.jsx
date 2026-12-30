import { useEffect, useRef } from 'react'

/* A phone drawn in dots that comes apart into its layers, inside an amber ring. */
const W = 15, H = 29
const inside = (x, y) => {                       // rounded-rectangle outline of the phone
  const dx = Math.max(0, Math.abs(x) - (W / 2 - 2.6)), dy = Math.max(0, Math.abs(y) - (H / 2 - 2.6))
  return dx * dx + dy * dy <= 6.8
}
const box = (x, y, l, t, r, b) => x >= l && x <= r && y >= t && y <= b
const LAYERS = [
  { name: 'Back cover', on: (x, y) => !(Math.hypot(x + 4, y + 10.5) < 1.6 || Math.hypot(x + 4, y + 6.4) < 1.6) },
  { name: 'Board', on: (x, y) => box(x, y, -6, -13, 6, -3) || box(x, y, -6, 11, 6, 13) || box(x, y, 4, -3, 6, 11), amber: (x, y) => box(x, y, -3, -10, 1, -7) || box(x, y, 3, -6, 5, -4) },
  { name: 'Battery', on: (x, y) => box(x, y, -6, -1.5, 3, 10) },
  { name: 'Display', on: (x, y) => !(Math.abs(y + 12) < 0.6 && Math.abs(x) < 1.6) },
]

export default function ExplodedPhone() {
  const ref = useRef(null)
  useEffect(() => {
    const cv = ref.current
    if (!cv || !window.matchMedia) return undefined          // no canvas in the test environment
    const c = cv.getContext('2d')
    if (!c) return undefined
    const S = 600, dpr = Math.min(2, window.devicePixelRatio || 1)
    cv.width = cv.height = S * dpr
    c.scale(dpr, dpr)
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const pts = LAYERS.map(L => {
      const out = []
      for (let i = 0; i < W * 1.5; i++) for (let j = 0; j < H * 1.5; j++) {
        const x = i / 1.5 - W / 2 + 0.33, y = j / 1.5 - H / 2 + 0.33
        if (inside(x, y) && L.on(x, y)) out.push([x, y, !!L.amber?.(x, y)])
      }
      return out
    })
    let raf = 0
    const t0 = performance.now()
    const draw = now => {
      const s = still ? 9 : (now - t0) / 1000
      const open = still ? 1 : 1 - Math.pow(1 - Math.min(1, Math.max(0, s - 0.4) / 2.2), 3)
      const turn = still ? 0.62 : 0.62 + Math.sin(s * 0.22) * 0.1
      c.clearRect(0, 0, S, S)
      c.beginPath(); c.arc(S / 2, S / 2, 284, 0, 7)
      c.fillStyle = 'rgba(255,255,255,.055)'; c.fill()
      c.strokeStyle = 'rgba(242,182,50,.75)'; c.lineWidth = 1.2; c.stroke()
      const cos = Math.cos(turn), sin = Math.sin(turn), k = 14.6
      pts.forEach((P, n) => {
        const lift = (n - 1.5) * (10 + open * 88)
        const px = (x, y) => S / 2 + (x * cos - y * sin) * k
        const py = (x, y) => S / 2 + (x * sin + y * cos) * k * 0.52 - lift
        for (const [x, y, hot] of P) {
          c.fillStyle = hot ? '#f2b632' : `rgba(255,255,255,${0.26 + n * 0.13})`
          c.fillRect(px(x, y), py(x, y), hot ? 3 : 2, hot ? 3 : 2)
        }
      })
      if (!still) raf = requestAnimationFrame(draw)
    }
    raf = requestAnimationFrame(draw)
    return () => cancelAnimationFrame(raf)
  }, [])
  return <canvas ref={ref} aria-hidden="true" />
}
