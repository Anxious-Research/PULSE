import {
  $apiRequestScope,
  ambientOwnerConnectionId,
  capabilityScoped,
  pulseApi,
  type ResolvedOwner
} from '@/api/client'
import { queryClient } from '@/lib/query-client'

import type { Heartbeat } from './continuity'

// /brain/life is the existing wire contract. All surfaces address the same profile.
export type Attention = {
  id: string
  kind: 'approval' | 'repair' | 'app' | 'project' | 'blocked' | 'verified' | 'message' | 'model' | 'update'
  text: string
  result?: string
  folder?: boolean
  section?: 'Today' | 'Projects' | 'Controls'
}

export type Presence = {
  notice?: Attention
  revision?: string
  enabled: boolean
  heartbeat?: Heartbeat
  paused?: boolean
  alert?: { id: string; at: number; kind: 'message' | 'verified' | 'approval' }
  working?: boolean
  queued?: number
  watching?: boolean
}

export function pulseRuntime(scope: ResolvedOwner = $apiRequestScope.get()) {
  const { connectionId, profile } = scope

  const request = {
    ...capabilityScoped({ connectionId, profile }),
    path: '/api/brain/life?profile=' + encodeURIComponent(profile || 'default')
  }

  const detailKey = ['pulse-life', connectionId, profile] as const
  const presenceKey = ['life-presence', connectionId, profile] as const

  const active = () => {
    const current = $apiRequestScope.get()

    return current.connectionId === connectionId && current.profile === profile
  }

  const command = async (body: Record<string, string>) => {
    if (!active()) {throw new Error('PULSE profile changed')}

    const result = await pulseApi<{ ok?: boolean; path?: string; token?: string; criteria?: string }>({
      ...request,
      method: 'POST',
      body
    })

    if (!active()) {throw new Error('PULSE profile changed')}

    if (result.ok === false && body.action !== 'latest_result') {throw new Error('PULSE declined the change')}

    if (body.action !== 'latest_result') {
      await Promise.all([detailKey, presenceKey].map(queryKey => queryClient.invalidateQueries({ queryKey })))
    }

    return result
  }

  return {
    refresh: () => queryClient.invalidateQueries({ queryKey: detailKey }),
    detailKey,
    presenceKey,
    command,
    snapshot: <T>() => pulseApi<T>(request),
    presence: () => pulseApi<Presence>({ ...request, path: request.path.replace('/life?', '/life/presence?') }),
    reveal: async (id = '') => {
      if (!active() || ambientOwnerConnectionId() !== 'local') {return false}

      try {
        const result = await command({ action: 'latest_result', id })

        return !!(active() && result.ok && result.path && (await window.pulseDesktop?.revealPath?.(result.path)))
      } catch {
        return false
      }
    }
  }
}
