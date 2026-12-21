import './pulse-mark.css'

import { useStore } from '@nanostores/react'
import { type PointerEvent, useId } from 'react'

import { $composerDraft } from '@/store/composer'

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
      aria-hidden="true"
      className="pulse-orb text-(--ui-accent)"
      data-state={state}
      onPointerLeave={e => {
        e.currentTarget.style.removeProperty('--lean-x')
        e.currentTarget.style.removeProperty('--lean-y')
      }}
      onPointerMove={lean}
    >
      <svg height="100%" viewBox="0 0 120 120" width="100%">
        <defs>
          <radialGradient cx="43%" cy="41%" id={id + 'light'} r="57%">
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
          <circle cx="60" cy="60" fill={'url(#' + id + 'light)'} r="43" />
          {contours.map((paths, n) => (
            <g
              className={'pulse-orb-layer layer-' + n}
              fill="none"
              key={n}
              stroke={'url(#' + id + 'ink)'}
              strokeWidth=".7"
            >
              {paths.map((d, i) => (
                <path d={d} key={i} opacity={0.32 + i * 0.04} />
              ))}
            </g>
          ))}
          <circle className="pulse-orb-core" cx="60" cy="60" fill="currentColor" r="6" />
        </g>
      </svg>
    </div>
  )
}
