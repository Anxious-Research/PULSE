/**
 * Quiet Signal semantic layer (`--pv-*`) — the single source of truth for the
 * PULSE visual language (docs/redesign/03-visual-language.md §3).
 *
 * The `pulse-signal` theme ships these values directly. Every other theme
 * (built-in preset, backend skin, VS Code import, user theme) derives the same
 * shape through role mappings so no surface can lose a token when the user
 * switches appearance.
 */
import { ensureContrast, mix, parseColor, relativeLuminance } from './color'
import type { ThemePresetColors } from './theme-presets'

export interface SignalTokens {
  canvas: string
  surface: string
  surfaceSubtle: string
  surfaceRaised: string
  ink: string
  ink2: string
  ink3: string
  hairline: string
  borderStrong: string
  signal: string
  signalHover: string
  signalSoft: string
  pulse: string
  pulseSoft: string
  success: string
  warning: string
  danger: string
}

export interface SignalTokenOverrides {
  light?: Partial<SignalTokens>
  dark?: Partial<SignalTokens>
}

/** Default theme "PULSE Signal": Paper (light) and Ink (dark). Exact §3.1 values. */
export const PULSE_SIGNAL_TOKENS: { light: SignalTokens; dark: SignalTokens } = {
  light: {
    canvas: '#F7F6F3',
    surface: '#FFFFFF',
    surfaceSubtle: '#F0EEE9',
    surfaceRaised: '#FFFFFF',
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
  },
  dark: {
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
  }
}

const INFO_LIGHT = '#0B6E82'
const INFO_DARK = '#43CDE3'

/** True when the palette paints a dark field (handles bright-in-dark skins). */
export function isDarkPalette(colors: Pick<ThemePresetColors, 'background'>): boolean {
  const luminance = relativeLuminance(colors.background)
  return luminance !== null && luminance < 0.5
}

/**
 * Map any theme palette onto the `--pv-*` roles.
 *
 * - `pulse-signal` supplies all 17 tokens as explicit overrides.
 * - Every other theme maps its existing roles (background→canvas, foreground→ink,
 *   primary→signal, …). Text roles are contrast-floored against the canvas so an
 *   imported theme's faint muted ink never becomes unreadable meta text.
 * - `pulse` (live/automation) is the theme's explicit `live` colour when present,
 *   otherwise a cyan-leaning mix of the theme accent + info hue.
 */
export function resolveSignalTokens(
  colors: ThemePresetColors,
  isDark: boolean,
  overrides?: SignalTokenOverrides
): SignalTokens {
  const semantic = isDark ? PULSE_SIGNAL_TOKENS.dark : PULSE_SIGNAL_TOKENS.light
  // Some first-party presets express tonal slots with CSS `color-mix(...)`
  // strings that cannot be measured here. Fall back to the mode's semantic
  // token for those slots so every `--pv-*` value stays a parseable colour.
  const usable = (value: string | undefined, fallback: string): string =>
    value && parseColor(value) ? value : fallback

  const canvas = usable(colors.background, semantic.canvas)
  const surface = usable(colors.card, semantic.surface)
  const signal = usable(colors.primary, semantic.signal)
  const foreground = usable(colors.foreground, semantic.ink)
  const mutedInk = usable(colors.mutedForeground, semantic.ink3)
  const border = usable(colors.border, semantic.hairline)
  const destructive = usable(colors.destructive, semantic.danger)
  const live = usable(colors.live, '')
  const liveSoft = usable(colors.liveSoft, '')
  const derivedPulse = live || mix(signal, isDark ? INFO_DARK : INFO_LIGHT, 0.62)

  const derived: SignalTokens = {
    canvas,
    surface,
    surfaceSubtle: usable(colors.muted, semantic.surfaceSubtle),
    surfaceRaised: usable(colors.popover, semantic.surfaceRaised),
    ink: foreground,
    ink2: ensureContrast(mix(foreground, mutedInk, 0.4), canvas, 4.5),
    ink3: ensureContrast(mutedInk, canvas, 4.5),
    hairline: border,
    borderStrong: ensureContrast(mix(border, foreground, 0.45), surface, 3),
    signal,
    signalHover: mix(signal, isDark ? '#ffffff' : '#000000', 0.16),
    signalSoft: usable(colors.accent, semantic.signalSoft),
    pulse: ensureContrast(derivedPulse, surface, 4.5),
    pulseSoft: liveSoft || mix(surface, derivedPulse, isDark ? 0.2 : 0.12),
    success: ensureContrast(semantic.success, surface, 4.5),
    warning: ensureContrast(semantic.warning, surface, 4.5),
    danger: ensureContrast(destructive, surface, 4.5)
  }

  const override = (isDark ? overrides?.dark : overrides?.light) ?? {}
  return { ...derived, ...override }
}

/** CSS custom properties emitted by the theme engine (`--pv-*`). */
export function signalTokenCssVars(tokens: SignalTokens): Record<string, string> {
  return {
    '--pv-canvas': tokens.canvas,
    '--pv-surface': tokens.surface,
    '--pv-surface-subtle': tokens.surfaceSubtle,
    '--pv-surface-raised': tokens.surfaceRaised,
    '--pv-ink': tokens.ink,
    '--pv-ink-2': tokens.ink2,
    '--pv-ink-3': tokens.ink3,
    '--pv-hairline': tokens.hairline,
    '--pv-border-strong': tokens.borderStrong,
    '--pv-signal': tokens.signal,
    '--pv-signal-hover': tokens.signalHover,
    '--pv-signal-soft': tokens.signalSoft,
    '--pv-pulse': tokens.pulse,
    '--pv-pulse-soft': tokens.pulseSoft,
    '--pv-success': tokens.success,
    '--pv-warning': tokens.warning,
    '--pv-danger': tokens.danger
  }
}
