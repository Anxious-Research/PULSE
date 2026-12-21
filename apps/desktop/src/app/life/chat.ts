import { $apiRequestScope, ambientOwnerConnectionId } from '@/api/client'

import { pulseRuntime } from './runtime'

// Take the owner scope at submission. A late acceptance must never use a different profile.
export function captureWorkRequest(text: string) {
  if (ambientOwnerConnectionId() !== 'local' || !text || text.length > 500 || text.startsWith('/')) {return}

  if (
    !/\b(use|using|watch|computer use|desktop work|app work|daily plan|calendar|projects?|repo|codebase|folder|files?|csv|json|python|tests?|release notes|keep|while|every day|background|automatically|khud se|apne aap|raho|rehna|rahe|roz|hamesha|hmesha)\b/i.test(
      text
    )
  )
    {return}

  const scope = { ...$apiRequestScope.get() }

  return async () => {
    const current = $apiRequestScope.get()

    if (
      scope.profile !== current.profile ||
      scope.connectionId !== current.connectionId ||
      ambientOwnerConnectionId() !== 'local'
    )
      {return}

    await pulseRuntime(scope).command({ action: 'conversation', value: text })
  }
}
