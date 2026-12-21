// A compact view of the original answer. Never rewrite history, tool payloads,
// or the text copied from the full response. Speech consumes the same prefix.
const fullRequest =
  /\b(detail(?:ed|s)?|explain|full|complete|step.by.step|write|draft|code|translate|list|compare|long|poora|pura|sab|samjhao|vistaar|likho|padho)\b|विस्तार|समझा|पूरा|लिखो/i

const caution =
  /\b(warning|danger|unsafe|urgent|risk|emergency|approval|confirm|permission|failed|irreversible|caution|except|unless|lekin|magar|however)\b|⚠|चेतावनी/i

export function companionReply(text: string, request: string) {
  if (text.length < 220 || fullRequest.test(request) || caution.test(text)) {return text}

  // Keep structured deliverables and links intact. Only collapse plain prose
  // at a complete thought, never in a decimal, URL, code block or list.
  if (/(?:^|\n)\s*(?:[-*#>]|\d+[.)] )|[`|\[\]]|https?:/m.test(text)) {return text}
  const lead = text.match(/^(.{12,320}?[.!?।])\s*\n\s*\n/u)?.[1]

  if (lead) {return lead}
  const sentences = text.match(/^(.{10,160}?[.!?।] +.{10,160}?[.!?।])\s/u)?.[1]

  return sentences && sentences.length < text.length - 55 ? sentences : text
}
