import { useStore } from '@nanostores/react'
import { useQuery } from '@tanstack/react-query'
import { useEffect } from 'react'
import { $apiRequestScope, ambientOwnerConnectionId, capabilityScoped, pulseApi } from '@/api/client'
import { LIFE_ROUTE } from '@/app/routes'
import { dispatchNativeNotification } from '@/store/native-notifications'

type Event = { id: string; at: number; kind: 'message' | 'verified' }
type Presence = { enabled: boolean; paused?: boolean; alert?: Event }

export function useLifeAlerts() {
  const scope = useStore($apiRequestScope)
  const local = ambientOwnerConnectionId() === 'local'
  const { data } = useQuery({
    queryKey: ['life-presence', scope.connectionId, scope.profile],
    queryFn: () =>
      pulseApi<Presence>({
        ...capabilityScoped(scope),
        path: '/api/brain/life/presence?profile=' + encodeURIComponent(scope.profile || 'default')
      }),
    enabled: local,
    refetchInterval: q => (q.state.data?.enabled ? 60000 : false),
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
      body: event.kind === 'message' ? 'I have a check-in for you.' : 'A verified project result is ready.',
      global: true,
      tag: 'life',
      activate: LIFE_ROUTE
    })
  }, [data, scope, local])
}
