import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { speechAssets } from '@/api/system'

import { ENUM_OPTIONS } from './constants'

const languages: Record<string, string> = {
  h: 'Hindi', a: 'US English', b: 'UK English', e: 'Spanish', f: 'French', i: 'Italian', p: 'Portuguese'
}

export const voiceLabels = Object.fromEntries(ENUM_OPTIONS['tts.kokoro_82m.voice'].map(id => [
  id, `${id[3].toUpperCase()}${id.slice(4)} · ${id[1] === 'm' ? 'Male' : 'Female'} · ${languages[id[0]]}`
]))

export function SpeechDownload({ model, voice, apply }: { model: string; voice?: string; apply?: () => void }) {
  const client = useQueryClient()
  const queryKey = ['speech-assets', model, voice]
  const preset = voice || 'hf_alpha'

  const { data, isError, refetch } = useQuery({
    queryKey,
    queryFn: () => speechAssets(model, preset),
    refetchInterval: q => q.state.data?.state === 'downloading' ? 2000 : false,
    retry: false
  })

  const download = useMutation({
    mutationFn: () => speechAssets(model, preset, true),
    onSuccess: result => client.setQueryData(queryKey, result)
  })

  if (isError) {return <button onClick={() => void refetch()} type="button">Retry status check</button>}

  if (!data) {return <span>Checking downloads…</span>}

  if (data.state === 'unsupported') {return <span>Requires Apple Silicon</span>}

  if (data.state === 'ready') {return (
    <span className="inline-flex items-center gap-2">
      Ready on this Mac · {voice ? 'Model and voice downloaded' : 'Model downloaded'}
      {apply && <button className="font-medium underline" onClick={apply} type="button">Use now</button>}
    </span>
  )}

  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      Model {data.model ? 'downloaded' : 'missing'}
      {voice && (data.voice ? ' · Voice downloaded' : ' · Voice missing')}
      {data.total && (
        <span>{Math.floor((data.downloaded ?? 0) / 1e6)} / {Math.ceil(data.total / 1e6)} MB</span>
      )}
      {data.state === 'downloading' || download.isPending ? ' · Downloading…' :
        (
          <button className="font-medium text-primary underline" onClick={() => download.mutate()} type="button">
            {download.isError || data.state === 'failed' ? 'Retry download' : 'Download'}
          </button>
        )}
    </span>
  )
}
