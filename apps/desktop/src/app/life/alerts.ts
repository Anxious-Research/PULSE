import { useStore } from '@nanostores/react'
import { useQuery } from '@tanstack/react-query'
import { useEffect } from 'react'

import { $apiRequestScope, ambientOwnerConnectionId } from '@/api/client'
import { LIFE_ROUTE } from '@/app/routes'
import { dispatchNativeNotification } from '@/store/native-notifications'
import { $connection } from '@/store/session'

import { pulseRuntime } from './runtime'

// The connection can become ready without changing the profile or the registry key.
// Home, Activity and notifications must wait for the same local startup request.
export function useLifeArrival() {
  const scope = useStore($apiRequestScope)
  const connection = useStore($connection)
  const local = connection?.mode === 'local' && ambientOwnerConnectionId() === 'local'
  const runtime = pulseRuntime(scope)

  const arrival = useQuery({
    queryKey: ['life-arrival', scope.connectionId, scope.profile],
    enabled: local,
    retry: 4,
    staleTime: Infinity,
    gcTime: 30000,
    queryFn: () => runtime.command({ action: 'arrive' })
  })

  return { scope, runtime, local, arrival }
}

export function useLifeAlerts() {
  const { scope, runtime, local, arrival } = useLifeArrival()

  const { data } = useQuery({
    queryKey: runtime.presenceKey,
    queryFn: runtime.presence,
    enabled: local && (arrival.isSuccess || arrival.isError),
    refetchInterval: q =>
      q.state.data?.working || q.state.data?.queued ? 2500 : q.state.data?.watching ? 8000 : 20000,
    refetchIntervalInBackground: true,
    retry: false
  })

  // The lightweight profile clock invalidates the detailed view only when work changes.
  const revision = data?.revision
  const { connectionId, profile } = scope
  useEffect(() => {
    if (local && revision) {void pulseRuntime({ connectionId, profile }).refresh()}
  }, [revision, local, connectionId, profile])
  useEffect(() => {
    const event = data?.alert

    if (!local || !data?.enabled || data.paused || !event || Date.now() / 1000 - event.at > 1800) {return}
    const key = 'pulse:life-alert:' + JSON.stringify([scope.connectionId, scope.profile])
    const stamp = event.id + '-' + event.at

    if (localStorage.getItem(key) === stamp) {return}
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
