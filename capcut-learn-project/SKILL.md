---
name: capcut-learn-project
description: Teach the capcut skill a new CapCut feature or technique - decode how CapCut stores it, write the verified fact into the skill, and optionally code a helper or builder for it. Use when the user runs /capcut-learn-project, shows a new trick they did in CapCut, says "add this to the skill", "remember how this works", or when an edit needed something the capcut skill did not know.
---

# capcut-learn-project

Grows the `capcut` skill (`~/.claude/skills/capcut/`, a link into the user's capcut-skills git repo). Read its
`SKILL.md` and `reference/format.md` first, so you add to what is there instead of repeating it.

## 1. Sort it: core or preset?

- **Core** (`capcut`): how CapCut works. True for every user and every client. This repo may be public.
- **Preset** (`capcut-<client>`): a client's choices (their font, their sounds, their rules, their template).

Client names, client project names, brand details, personal paths and account names never go into core. When a
technique was found on a client project, describe the technique and keep the client out.

The test for a sentence: would it be just as true for another client? Then it is core, even when it was learned
on a client's video and even when the session is working in that client's preset. A field name from
`draft_info.json`, or what CapCut, Whisper or ffmpeg does, is always core; the preset keeps the client's value and
a pointer ("capcut `reference/format.md`, <section>"). Why: an edit for one client never loads another client's
preset, so a mechanism written there is lost to every other edit.

## 2. Decode it

If the user did it by hand in CapCut, find it in that project's `draft_info.json` (CapCut can stay open for
reading). When it is unclear which fields matter: ask the user for a copy of the project without the change, or to
copy the project and make exactly one change, then
`python3 ~/.claude/skills/capcut/scripts/diff.py "before" "after"`.

## 3. Prove it by writing

A fact read from a file is a guess until a project written by script shows it in CapCut. Build a small test with
`capcut.copy_project()` (never write the user's project) and ask the user to open it in CapCut and report what they
see (use computer use only if they ask). A failed test is a finding too: note it.

## 4. Write it down

- A format fact: add it to `reference/format.md` in the matching section, with how and when it was verified
  ("Verified by writing, 2026-10-19: ..."). Keep the existing tone: short, exact, values and field names.
- A whole technique (several steps, like inverted captions): its own `reference/<technique>.md` with the steps in
  CapCut terms, what it looks like in the file, and the script call. Add a row to the Files table in `SKILL.md`.
- A new section in `format.md` also gets a line in the section table in `SKILL.md`. Without it the section is
  found only by someone reading the whole file.
- Code only when it will be reused: a function in `scripts/capcut.py`, or one script per technique. Leave one
  runnable check for any non-trivial logic. Remove anything the new fact proves wrong.
- In a preset: write the rule as it stands now. A rule the user replaced is deleted, not kept under the new one;
  the story of a video (what was built, what the user changed, what was tried) goes into `HISTORY.md` beside the
  preset's `SKILL.md`. Why: the whole `SKILL.md` loads on every edit, and an old note next to the rule that
  overrides it gets followed.

## 5. Hand over

Show the user the diff of the capcut-skills repo (`git -C <repo> diff`, repo path: `readlink ~/.claude/skills/capcut`).
Commit only after they say so; never push unless asked.
