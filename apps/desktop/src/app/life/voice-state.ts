import { atom } from 'nanostores'

import type { WakeIndicatorVoiceStatus } from '@/lib/wake-indicator'

export const $mainVoicePhase = atom<WakeIndicatorVoiceStatus | 'off'>('off')
