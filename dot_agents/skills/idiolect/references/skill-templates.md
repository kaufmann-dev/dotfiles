# Templates for Generated Personal Voice Skills

Use these templates when compiling the approved voice profile in section 5 of the `idiolect` skill. Fill the placeholders, remove empty optional sections (such as `Register and genre modes` if none were approved), and keep every line free of raw corpus quotes, private facts, or segment IDs.

---

## 1. `<skill-name>/SKILL.md`

```markdown
---
name: <skill-name>
description: Rewrite or draft supplied text in <voice-label>'s documented writing voice. Use only when the user explicitly invokes this skill for voice matching; do not use it for authorship detection or detector evasion.
---

# Write in <voice-label>'s voice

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
```

---

## 2. `<skill-name>/references/voice-profile.md`

```markdown
# Voice profile: <voice-label>

Use this profile as evidence-backed editorial guidance, not as a quota or caricature.

## Voice summary

<2-3 sentence summary approved in review.>

## Priority

Follow explicit user instructions first, then content preservation, then genre and language conventions, then any sample provided in the current request, and finally these voice preferences.

## Languages and regional conventions

- <Language, spelling variety, quotation style, or address convention.>

## Core preferences

- **<Short trait label>** (*preference* | *provisional*) — <Concrete runtime instruction.>
  *Scope:* languages <...>; genres <...>; registers <...>.

## Register and genre modes

### <Mode label>

**When to use:** <Concrete trigger describing genre, audience, or register.>

- **<Short mode trait label>** (*preference* | *provisional*) — <Concrete runtime instruction.>

## Avoid

- <Evidenced anti-pattern or conflicting LLM habit, with scope if narrower than all prose.>

## Calibration pairs

Use these synthetic pairs to anchor cadence, sentence shape, transitions, and restraint — never their invented topics.

1. **Neutral:** <One-to-three sentence neutral/generic LLM baseline on invented generic subject.>
   **In voice:** <Matching rewrite demonstrating the approved voice traits.>

2. **Neutral:** <...>
   **In voice:** <...>

## Boundaries and uncertainties

- <Genres, registers, or languages not evidenced in the corpus; fall back to standard genre conventions there.>
```

---

## 3. `<skill-name>/agents/openai.yaml`

```yaml
interface:
  display_name: "Write like <voice-label>"
  short_description: "Rewrite or draft text in <voice-label>'s documented voice"
  default_prompt: "Use $<skill-name> to rewrite this text in my documented voice."

policy:
  allow_implicit_invocation: false
```
