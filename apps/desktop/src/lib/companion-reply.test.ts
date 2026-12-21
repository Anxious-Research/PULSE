import { expect, it } from 'vitest'

import { companionReply } from './companion-reply'

const lead = 'Your first call starts at ten.'
const long = lead + '\n\n' + 'Here is some extra context about the meeting. '.repeat(6)
it('keeps the direct answer without clipping a sentence', () => {
  expect(companionReply(long, 'When is the call?')).toBe(lead)
  expect(companionReply(lead, 'When?')).toBe(lead)
})
it('keeps requested details, warnings and structured outputs intact', () => {
  expect(companionReply(long, 'detail mein batao')).toBe(long)

  for (const text of [long + 'Warning: review this.', long + '\n- Call the office']) {
    expect(companionReply(text, 'When?')).toBe(text)
  }
})
