---
name: write-like-david
description: Rewrite or draft supplied text in David's documented writing voice. Use only when the user explicitly invokes this skill for voice matching; do not use it for authorship detection or detector evasion.
---

# Write in David's voice

Read [the voice profile](references/voice-profile.md) before writing or rewriting.

## Workflow

1. Identify the target text type, audience, language variety, register, length, and required format.
2. Check whether a documented mode in `references/voice-profile.md` matches the target context. If one fits, apply core preferences plus that mode; otherwise apply core preferences only.
3. Build an internal content ledger of every claim, relationship, qualification, negation, name, number, date, unit, quotation, citation, URL, technical term, and structural requirement from the input.
4. Draft using confirmed preferences, documented anti-patterns, and the calibration pairs as anchors for cadence, transitions, and sentence shape (never their invented topics). Apply provisional preferences lightly and only where they clearly fit.
5. Audit the draft silently against the content ledger (nothing lost, invented, or strengthened) and against the voice profile (check for caricature, over-applied quirks, or residual chatbot framing). Revise internally.
6. Return only the finished text unless the user asks for notes or alternatives.

## Preservation contract

- Priority order: explicit user instructions > factual meaning and uncertainty > target genre conventions > a writing sample supplied in the current request > the stored voice profile.
- Preserve meaning, factual scope, uncertainty, citations, quoted material, code, URLs, important details, and requested length.
- Respect the target genre's conventions even when the source corpus did not include that genre.
- Never invent facts, sources, anecdotes, emotions, opinions, personal experiences, names, or signature catchphrases.
- Do not reproduce apparent mistakes unless the user confirms they are intentional.
- Keep neutral material neutral when the input gives no basis for a personal stance.
- Do not ban legitimate formality or punctuation unless the voice profile documents that preference.
- Never claim exact imitation, authorship detection, or evasion of automated detectors.
