import { $apiRequestScope, ambientOwnerConnectionId, capabilityScoped, pulseApi } from '@/api/client'
import { queryClient } from '@/lib/query-client'

// Take the owner scope at submission. A late acceptance must never use a different profile.
export function captureWorkRequest(text: string) {
  if (ambientOwnerConnectionId() !== 'local' || !text || text.length > 500 || text.startsWith('/')) return
  if (
    !/\b(use|using|watch|computer use|desktop work|app work|daily plan|calendar|projects?|repo|codebase|folder|files?|csv|json|python|tests?|release notes|keep|while|every day|background|automatically|khud se|apne aap|raho|rehna|rahe|roz|hamesha|hmesha)\b/i.test(
      text
    )
  )
    return
  const scope = { ...$apiRequestScope.get() }
  return async () => {
    const current = $apiRequestScope.get()
    if (
      scope.profile !== current.profile ||
      scope.connectionId !== current.connectionId ||
      ambientOwnerConnectionId() !== 'local'
    )
      return
    await pulseApi({
      ...capabilityScoped(scope),
      path: '/api/brain/life?profile=' + encodeURIComponent(scope.profile || 'default'),
      method: 'POST',
      body: { action: 'conversation', value: text }
    })
    await Promise.all(
      ['life-presence', 'pulse-life'].map(name =>
        queryClient.invalidateQueries({ queryKey: [name, scope.connectionId, scope.profile] })
      )
    )
  }
}
