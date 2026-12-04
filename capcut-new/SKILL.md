---
name: capcut-new
description: Create a client preset for CapCut editing - a private skill capcut-<client> that captures one client's style (template project, captions, transitions, sound, B-roll rules, brand kit) on top of the capcut skill. Use when the user runs /capcut-new, or wants to set up / save / define a new client, style, profile or preset for CapCut edits.
---

# capcut-new

Makes `~/.claude/skills/capcut-<client>/`, invoked afterwards as `/capcut-<client>`. A preset holds only what is
specific to one client. CapCut mechanics stay in the `capcut` skill; read its `SKILL.md` first.

Two rules for what goes into a preset, now and later (the reasons are in the `capcut` skill, "Where new knowledge
goes"):
- **No mechanism.** A field name from `draft_info.json`, or what CapCut, Whisper or ffmpeg does, goes into the
  `capcut` skill. The preset keeps the client's value and a pointer. Other clients' edits never load this file.
- **Current rules only.** A rule the user replaces is deleted, not kept under the new one. What happened on which
  video goes into `HISTORY.md` beside `SKILL.md`, which is read only when someone asks for it.

Presets are private: they live only in `~/.claude/skills/`, never in the capcut-skills repo.

## Steps

1. **Name.** Ask for a short client name; the folder is `capcut-<name>` in lower case with hyphens. Refuse `new`,
   `learn`, `clear` (taken) and an existing folder name.

2. **Template project.** The best source of a style is a CapCut project the user made by hand in that style. Ask
   for its name, then read it (CapCut can stay open for reading):
   - canvas size and fps, tracks and what is on each
   - caption style: font, size, colour, stroke/shadow/glow, position, words per caption, animations
   - transitions, effects, filters, adjustment layers (look up names and ids in `~/.claude/capcut/catalog/index.md`)
   - music and sound-effect tracks, volumes, where the files live
   Write down what you found and show it to the user as a short list; ask what is a rule and what was a one-off.

3. **Ask what a project file cannot show.** Keep it to what changes the edit:
   - Who is the audience, what language, what platform (9:16? 16:9?)
   - Pacing: cut rhythm, zooms, how much B-roll, where it comes from (stock account? their own footage?)
   - Captions: casing, censoring, hyphenation of long words
   - Hard rules from the client or brand kit (things never to show or say), and where the brand kit lives
   - What the user decides by hand and Claude must leave out (often: music)

4. **Write the preset** from the skeleton below. Keep facts, not opinions; date them. Put paths as `~/…`.
   If the client needs code (a builder script, card animations), put it in the preset's `scripts/`, import the core
   helpers from `~/.claude/skills/capcut/scripts/capcut.py` instead of copying them.

5. **Check.** Read the new `SKILL.md` back to the user in a few lines and tell them to try `/capcut-<name>`. It is
   picked up without a restart (if `~/.claude/skills/` did not exist when the session started: `/reload-skills`).

## Skeleton

```markdown
---
name: capcut-<name>
description: Edit a CapCut project in <client>'s style (<two or three defining traits>). Use when the user runs /capcut-<name>, or wants a video edited for <client / brand / channel>.
---

# capcut-<name>

Preset for <client>. Uses the `capcut` skill for all CapCut mechanics: read `~/.claude/skills/capcut/SKILL.md` first.

## Template
CapCut project `<name>`: what to copy from it (caption style, grading layer, transitions ...). Never edit it.

## Style
- Format: 9:16 1080x1920, 30 fps
- Captions: ...
- Cuts and zooms: ...
- Transitions / effects: ...
- Sound: ... (files in `~/…`)
- B-roll: ...

## Rules
- ... (client and brand-kit rules, each with where it came from and the date)

## Workflow
1. ...
```

Later learnings about this client's choices go into the preset; anything learned about how CapCut works goes
into `capcut` (via `/capcut-learn-project`), with a pointer here.
