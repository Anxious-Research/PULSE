import { useStore } from '@nanostores/react'
import { useId, type PointerEvent } from 'react'
import { $composerDraft } from '@/store/composer'
import './pulse-mark.css'

// Precompute the contours once. The compositor rotates three layers, never one timer per line.
const contours = Array.from({ length: 3 }, (_, band) =>
  Array.from({ length: 14 }, (_, ring) => {
    const phase = ring * 0.17 + (band * Math.PI) / 3
    return (
      Array.from({ length: 97 }, (_, i) => {
        const t = (2 * Math.PI * i) / 96
        const r = 34 + 5 * Math.sin(3 * t + phase) + 3 * Math.sin(2 * t - 2 * phase)
        const x = 60 + r * Math.cos(t)
        const y = 60 + r * (0.63 + ring * 0.026) * Math.sin(t)
        return (i === 0 ? 'M' : 'L') + x.toFixed(2) + ' ' + y.toFixed(2)
      }).join(' ') + 'Z'
    )
  })
)

export function PulseMark({
  busy = false,
  paused = false,
  listening = false
}: {
  busy?: boolean
  paused?: boolean
  listening?: boolean
}) {
  const id = useId().replace(/[^a-zA-Z0-9_-]/g, '')
  const composing = !!useStore($composerDraft).trim()
  const state = paused ? 'paused' : listening ? 'listening' : busy ? 'working' : composing ? 'listening' : 'ready'
  function lean(e: PointerEvent<HTMLDivElement>) {
    const rect = e.currentTarget.getBoundingClientRect()
    e.currentTarget.style.setProperty('--lean-x', ((e.clientX - rect.left) / rect.width - 0.5) * 10 + 'px')
    e.currentTarget.style.setProperty('--lean-y', ((e.clientY - rect.top) / rect.height - 0.5) * 10 + 'px')
  }
  return (
    <div
      className="pulse-orb text-(--ui-accent)"
      aria-hidden="true"
      data-state={state}
      onPointerMove={lean}
      onPointerLeave={e => {
        e.currentTarget.style.removeProperty('--lean-x')
        e.currentTarget.style.removeProperty('--lean-y')
      }}
    >
      <svg viewBox="0 0 120 120" width="100%" height="100%">
        <defs>
          <radialGradient id={id + 'light'} cx="43%" cy="41%" r="57%">
            <stop offset="0%" stopColor="currentColor" stopOpacity=".02" />
            <stop offset="70%" stopColor="currentColor" stopOpacity=".09" />
            <stop offset="88%" stopColor="currentColor" stopOpacity=".24" />
            <stop offset="100%" stopColor="currentColor" stopOpacity="0" />
          </radialGradient>
          <linearGradient id={id + 'ink'} x1="0" x2="1" y1="0" y2="1">
            <stop stopColor="currentColor" stopOpacity=".95" />
            <stop offset=".48" stopColor="currentColor" stopOpacity=".2" />
            <stop offset="1" stopColor="currentColor" stopOpacity=".85" />
          </linearGradient>
        </defs>
        <g className="pulse-orb-body">
          <circle cx="60" cy="60" r="43" fill={'url(#' + id + 'light)'} />
          {contours.map((paths, n) => (
            <g
              key={n}
              className={'pulse-orb-layer layer-' + n}
              fill="none"
              stroke={'url(#' + id + 'ink)'}
              strokeWidth=".7"
            >
              {paths.map((d, i) => (
                <path d={d} key={i} opacity={0.32 + i * 0.04} />
              ))}
            </g>
          ))}
          <circle className="pulse-orb-core" cx="60" cy="60" r="6" fill="currentColor" />
        </g>
      </svg>
    </div>
  )
}
