import { useStore } from '@nanostores/react'
import { useQuery } from '@tanstack/react-query'
import { useEffect } from 'react'
import { $apiRequestScope, ambientOwnerConnectionId } from '@/api/client'
import { LIFE_ROUTE } from '@/app/routes'
import { dispatchNativeNotification } from '@/store/native-notifications'

import { pulseRuntime } from './runtime'

export function useLifeAlerts() {
  const scope = useStore($apiRequestScope)
  const local = ambientOwnerConnectionId() === 'local'
  const runtime = pulseRuntime(scope)
  const arrival = useQuery({
    queryKey: ['life-arrival', scope.connectionId, scope.profile],
    enabled: local,
    retry: 4,
    staleTime: Infinity,
    gcTime: 0,
    queryFn: () => runtime.command({ action: 'arrive' })
  })
  const { data } = useQuery({
    queryKey: runtime.presenceKey,
    queryFn: runtime.presence,
    enabled: local && (arrival.isSuccess || arrival.isError),
    refetchInterval: q =>
      q.state.data?.enabled ? (q.state.data.working || q.state.data.queued ? 8000 : 30000) : false,
    refetchIntervalInBackground: true,
    retry: false
  })
  useEffect(() => {
    const event = data?.alert
    if (!local || !data?.enabled || data.paused || !event || Date.now() / 1000 - event.at > 1800) return
    const key = 'pulse:life-alert:' + JSON.stringify([scope.connectionId, scope.profile])
    const stamp = event.id + '-' + event.at
    if (localStorage.getItem(key) === stamp) return
    localStorage.setItem(key, stamp)
    dispatchNativeNotification({
      kind: 'backgroundDone',
      title: 'PULSE',
      body:
        event.kind === 'approval'
          ? 'An action needs your approval.'
          : event.kind === 'message'
            ? 'I have a check-in for you.'
            : 'A verified project result is ready.',
      global: true,
      tag: 'life',
      activate: LIFE_ROUTE
    })
  }, [data, scope, local])
}
