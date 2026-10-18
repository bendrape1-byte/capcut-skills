# Inverted captions (single word)

Each word shows the footage behind it with its brightness flipped, so over a light wall the letters are dark and over
a dark shirt they are light. Method found by hand in a CapCut project ("1017") (2026-10-17):

1. Adjustment layer over the clip.
2. Invert: flip the luma colour curve (top-left to bottom-right).
3. Mask the adjustment layer with a Text mask.
4. Use the adjustment layer as the caption: one segment per word, the mask's text is the word.

Builder: `scripts/inverted_captions.py`. **Verified by writing, 2026-10-19:** "1017 inverted" (319 words over
81.7 s) opened in CapCut, words appear on time and render inverted; CapCut saved it again without changing anything.

```bash
~/.claude/capcut/.venv/bin/python ~/.claude/skills/capcut/scripts/inverted_captions.py "<project>" "<project> inverted"
# restyle existing captions after changing one word by hand, and split a long word in two:
... inverted_captions.py "<project> inverted" "<project> v2" --restyle --template METACOGNITION --split METACOGNITION=4
```

`--template WORD` takes the style (every adjustment, curve and mask setting) from the first caption reading WORD,
undoing the long-word shrink that word itself got. `--restyle` keeps the words and timings already on the adjust
track instead of transcribing again, so hand fixes survive. `--split WORD=N` shows WORD as two captions cut after N
letters (`META-` / `COGNITION`), time shared by letter count. Verified by writing, 2026-10-19: "1017 inverted v2",
322 captions all carrying the hand-made look, COGNITION seen in CapCut in the new style.

The source project must have one finished inverted word on an adjust track. That word is the style template (font,
size, position); every caption is a clone of it. The script renders the main track's audio (all cuts, concatenated),
transcribes it with mlx-whisper, and writes one word per segment, upper case, without punctuation, back to back,
leaving the screen only in pauses over 0.6 s. Words longer than 8 letters are shrunk so they stay in frame
(`FIT` in the script; at 1017's size, 9-letter PARROTING already touched both edges of a 16:9 frame).
Not handled: a main track that mixes source files or speeds (the script stops and says so). Swear words and
slurs are written as spoken; censor them by hand if the client wants that.

## In the file

The adjust segment (`tracks[type=adjust].segments[]`) has `material_id` = a `placeholders` entry
(`{"type": "adjust", "name": "Adjust1"}`) and three `extra_material_refs`:

- `hsl`: neutral (hue/saturation/lightness 0), comes along with the curve.
- `color_curves`, resource 7501974767453474064, the inversion:
  ```json
  "luma": [
    {"anchor": {"x": 0.0, "y": 1.0}, "left_control": {"x": 0.0, "y": 1.0}, "right_control": {"x": 0.333, "y": 0.667}, "sync_direction_control": true},
    {"anchor": {"x": 1.0, "y": 0.0}, "left_control": {"x": 0.667, "y": 0.333}, "right_control": {"x": 1.0, "y": 0.0}, "sync_direction_control": true}],
  "red": [], "green": [], "blue": []
  ```
- `common_mask` with `resource_type: "text"`, `name: "Text"`, `category: "adjust"`, resource 7439320045261427201.
  The word is `text_config.content`; font in `font_name`/`font_resource_id` (Montserrat in 1017); size is
  `text_config.scale` (213.3 at `font_size` 40). `config.width/height` stay the same for every word, so they are not
  measured from the text. The shrink for long words multiplies `scale`, `width` and `height` by the same factor,
  verified to render smaller.

When you split a word in CapCut and retypes it, every copy keeps the same `constant_material_id`; the script does the
same. A compound clip is not in the saved 1017 (`materials.drafts` is empty, the adjust track sits
directly over the video), so the script does not make one.

## Colour adjustments on the adjustment layer

Seen 2026-10-19 after the user restyled one word by hand: once a project is saved, CapCut gives every adjust segment
one `materials.effects` entry per basic adjustment (`type`: brightness, contrast, saturation, shadow, white, black,
light_sensation; all resource 7501974767453474064, `value` = UI / 50 as in format.md), plus `hsl` entries per colour
range touched (`hsl_color_type`). A curve per channel sits in the same `color_curves` entry (`luma`, `red`, `green`,
`blue`). The hand-made look had saturation -0.34, light_sensation -1.0 and the red curve flipped as well as luma.
`light_sensation` is probably the UI's "Light" slider (not confirmed).
