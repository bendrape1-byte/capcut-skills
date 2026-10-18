---
name: capcut-learn
description: Teach the capcut skill a new CapCut feature or technique - decode how CapCut stores it, write the verified fact into the skill, and optionally code a helper or builder for it. Use when the user runs /capcut-learn, shows a new trick they did in CapCut, says "add this to the skill", "remember how this works", or when an edit needed something the capcut skill did not know.
---

# capcut-learn

Grows the `capcut` skill (`~/.claude/skills/capcut/`, a link into the user's capcut-skills git repo). Read its
`SKILL.md` and `reference/format.md` first, so you add to what is there instead of repeating it.

## 1. Sort it: core or preset?

- **Core** (`capcut`): how CapCut works. True for every user and every client. This repo may be public.
- **Preset** (`capcut-<client>`): a client's choices (their font, their sounds, their rules, their template).

Client names, client project names, brand details, personal paths and account names never go into core. When a
technique was found on a client project, describe the technique and keep the client out.

## 2. Decode it

If the user did it by hand in CapCut, find it in that project's `draft_info.json` (CapCut can stay open for
reading). When it is unclear which fields matter: ask the user for a copy of the project without the change, or to
copy the project and make exactly one change, then
`python3 ~/.claude/skills/capcut/scripts/diff.py "before" "after"`.

## 3. Prove it by writing

A fact read from a file is a guess until a project written by script shows it in CapCut. Build a small test with
`capcut.copy_project()` (never write the user's project), open it in CapCut if computer use is available and look
at the player, or ask the user to. Quit CapCut before the next write. A failed test is a finding too: note it.

## 4. Write it down

- A format fact: add it to `reference/format.md` in the matching section, with how and when it was verified
  ("Verified by writing, 2026-10-19: ..."). Keep the existing tone: short, exact, values and field names.
- A whole technique (several steps, like inverted captions): its own `reference/<technique>.md` with the steps in
  CapCut terms, what it looks like in the file, and the script call. Add a row to the Files table in `SKILL.md`.
- Code only when it will be reused: a function in `scripts/capcut.py`, or one script per technique. Leave one
  runnable check for any non-trivial logic. Remove anything the new fact proves wrong.

## 5. Hand over

Show the user the diff of the capcut-skills repo (`git -C <repo> diff`, repo path: `readlink ~/.claude/skills/capcut`).
Commit only after they say so; never push unless asked.
