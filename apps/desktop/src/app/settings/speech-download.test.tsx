import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import { speechAssets } from '@/api/system'

import { SpeechDownload, voiceLabels } from './speech-download'

vi.mock('@/api/system', () => ({ speechAssets: vi.fn() }))

it('downloads only after a click and updates the matching voice', async () => {
  vi.mocked(speechAssets)
    .mockResolvedValueOnce({ state: 'missing', model: true, voice: false })
    .mockResolvedValueOnce({ state: 'ready', model: true, voice: true })
  const apply = vi.fn()
  render(
    <QueryClientProvider client={new QueryClient()}>
      <SpeechDownload apply={apply} model="kokoro" voice="hm_psi" />
    </QueryClientProvider>
  )
  expect(voiceLabels.hm_psi).toContain('Male')
  fireEvent.click(await screen.findByText('Download'))
  fireEvent.click(await screen.findByText('Use now'))
  expect(apply).toHaveBeenCalledOnce()
  expect(speechAssets).toHaveBeenLastCalledWith('kokoro', 'hm_psi', true)
})
