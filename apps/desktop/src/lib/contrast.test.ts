import {
  PULSE_SIGNAL_TOKENS,
  resolveSignalTokens,
  type SignalTokens,
  signalTokenCssVars,
  THEME_PRESET_PALETTES,
  type ThemePresetPalette
} from '@pulse/shared'
import { contrastRatio } from '@pulse/shared/color'
import { describe, expect, it } from 'vitest'

const ratio = (a: string, b: string) => {
  const value = contrastRatio(a, b)
  if (value === null) throw new Error(`unparseable color pair: ${a} / ${b}`)
  return value
}

// docs/redesign/03-visual-language.md §3.2 — ratios are unit tests, not docs claims.
describe('PULSE Signal palette contrast (WCAG 2.2)', () => {
  const light = PULSE_SIGNAL_TOKENS.light
  const dark = PULSE_SIGNAL_TOKENS.dark

  const textPairs: Array<[keyof SignalTokens, keyof SignalTokens]> = [
    ['ink', 'canvas'],
    ['ink2', 'canvas'],
    ['ink3', 'canvas'],
    ['ink3', 'surfaceSubtle'],
    ['signal', 'surface'],
    ['pulse', 'surface'],
    ['success', 'surface'],
    ['warning', 'surface'],
    ['danger', 'surface']
  ]

  it.each(textPairs)('light: %s on %s clears 4.5:1', (fg, bg) => {
    expect(ratio(light[fg], light[bg])).toBeGreaterThanOrEqual(4.5)
  })

  it.each(textPairs)('dark: %s on %s clears 4.5:1', (fg, bg) => {
    expect(ratio(dark[fg], dark[bg])).toBeGreaterThanOrEqual(4.5)
  })

  it('primary button label is legible in both modes', () => {
    expect(ratio('#FFFFFF', light.signal)).toBeGreaterThanOrEqual(4.5)
    expect(ratio(dark.canvas, dark.signal)).toBeGreaterThanOrEqual(4.5)
  })

  it('control boundaries and focus rings clear the 3:1 UI floor', () => {
    expect(ratio(light.borderStrong, light.canvas)).toBeGreaterThanOrEqual(3)
    expect(ratio(dark.borderStrong, dark.surface)).toBeGreaterThanOrEqual(3)
    for (const [fg, bg] of [
      [light.signal, light.canvas],
      [light.signal, light.surface],
      [dark.signal, dark.canvas],
      [dark.signal, dark.surface]
    ] as const) {
      expect(ratio(fg, bg)).toBeGreaterThanOrEqual(3)
    }
  })

  it('pins the exact Paper and Ink values from the visual spec', () => {
    expect(light).toMatchObject({
      canvas: '#F7F6F3',
      surface: '#FFFFFF',
      surfaceSubtle: '#F0EEE9',
      ink: '#1B1D21',
      ink2: '#4A4F5A',
      ink3: '#5E6573',
      hairline: '#E4E1DA',
      borderStrong: '#7D8494',
      signal: '#3B53D9',
      signalHover: '#2F45C0',
      signalSoft: '#ECEEFC',
      pulse: '#0B6E82',
      pulseSoft: '#E3F3F6',
      success: '#16703F',
      warning: '#9A5B00',
      danger: '#C0362C'
    })
    expect(dark).toMatchObject({
      canvas: '#0A0B0F',
      surface: '#11131A',
      surfaceSubtle: '#161923',
      surfaceRaised: '#1C202C',
      ink: '#F3F5FA',
      ink2: '#B7BECD',
      ink3: '#8A93A6',
      hairline: '#232836',
      borderStrong: '#5F687C',
      signal: '#8FA5FF',
      signalHover: '#A9BAFF',
      signalSoft: '#1A2140',
      pulse: '#43CDE3',
      pulseSoft: '#0F2A31',
      success: '#43C383',
      warning: '#F0B04A',
      danger: '#FF6B6B'
    })
  })
})

describe('legacy themes map onto the --pv-* semantic layer', () => {
  const presets = Object.entries(THEME_PRESET_PALETTES)

  it.each(presets)('%s emits every token in both modes and keeps body ink legible', (name, rawPreset) => {
    const preset: ThemePresetPalette = rawPreset
    for (const [mode, colors, isDark] of [
      ['light', preset.colors, false],
      ['dark', preset.darkColors ?? preset.colors, true]
    ] as const) {
      const tokens = resolveSignalTokens(colors, isDark, preset.signal)
      const vars = signalTokenCssVars(tokens)
      expect(Object.keys(vars), `${name}/${mode}`).toHaveLength(17)
      expect(ratio(tokens.ink, tokens.canvas), `${name}/${mode} ink/canvas`).toBeGreaterThanOrEqual(4.5)
      expect(ratio(tokens.ink2, tokens.canvas), `${name}/${mode} ink2/canvas`).toBeGreaterThanOrEqual(4.5)
      expect(ratio(tokens.ink3, tokens.canvas), `${name}/${mode} ink3/canvas`).toBeGreaterThanOrEqual(4.5)
      expect(ratio(tokens.borderStrong, tokens.surface), `${name}/${mode} border`).toBeGreaterThanOrEqual(3)
      expect(vars['--pv-signal']).toBe(tokens.signal)
      expect(vars['--pv-pulse']).toBe(tokens.pulse)
    }
  })

  it('pulse-signal uses its explicit palette rather than role derivation', () => {
    const preset: ThemePresetPalette = THEME_PRESET_PALETTES['pulse-signal']
    const light = resolveSignalTokens(preset.colors, false, preset.signal)
    const dark = resolveSignalTokens(preset.darkColors!, true, preset.signal)
    expect(light).toEqual(PULSE_SIGNAL_TOKENS.light)
    expect(dark).toEqual(PULSE_SIGNAL_TOKENS.dark)
  })

  it('derives a cyan-leaning live accent when a theme has no explicit live colour', () => {
    const github = THEME_PRESET_PALETTES.github
    const tokens = resolveSignalTokens(github.colors, false)
    expect(tokens.signal).toBe(github.colors.primary)
    expect(tokens.pulse).not.toBe(tokens.signal)
  })
})
