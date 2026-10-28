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
322 captions all carrying the template word's settings, COGNITION seen in CapCut.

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
  `text_config.scale` (213.3 at `font_size` 40). `config.width/height` are only the mask's box: dragging a corner
  of a Text mask in CapCut scales the whole word with the width-to-height ratio locked (the user, 2026-10-21). After a
  hand resize CapCut stores height = scale x 0.00191 and a width that follows the word's length (GC VANK at
  `font_size` 40, "DayOnes", 2026-10-21: scale 133 -> height 0.254, 296.4 -> 0.565). Script clones that keep the
  template's box for every word render fine. To resize by script, multiply `scale`, `width` and `height` by the
  same factor (the shrink for long words does this, verified to render smaller).

When you split a word in CapCut and retypes it, every copy keeps the same `constant_material_id`; the script does the
same. A compound clip is not in the saved 1017 (`materials.drafts` is empty, the adjust track sits
directly over the video), so the script does not make one.

## Colour adjustments on the adjustment layer

Seen 2026-10-19 after the user restyled one word by hand: once a project is saved, CapCut gives every adjust segment
one `materials.effects` entry per basic adjustment (`type`: brightness, contrast, saturation, shadow, white, black,
light_sensation; all resource 7501974767453474064, `value` = UI / 50 as in format.md), plus `hsl` entries per colour
range touched (`hsl_color_type`). A curve per channel sits in the same `color_curves` entry (`luma`, `red`, `green`,
`blue`). The inverted-caption technique itself only flips `luma`; anything else on a template word is that video's look.

## How the curves combine (CapCut's shader)

Read from the curves shader, `AmazingFeature_curves/xshader/fshader.frag` inside the adjustment resource
(`Cache/effect/7501974767453474064/<hash>/`): per pixel, the `red`/`green`/`blue` curves run first, each on its own
channel of the source (C), then the `luma` curve runs on the source's Rec.709 luma (Y = 0.2126 R + 0.7152 G + 0.0722 B)
and sets the result's luma, keeping C's colour:

```
final = clamp(C + lutY(Y(src)) - Y(C), 0, 1)
```

So `luma` is a luminance curve, not a master RGB curve: a luma flip alone turns white into black and black into
white but keeps hues (a warm wall goes dark warm, not blue). The channel curves decide the hue of the letters, the
luma curve only their brightness. To give inverted captions a colour, shape the R/G/B curves for
the hue and the luma curve for the brightness: luma (0, 0.78)-(1, 0.08), red (0, 0.85)-(1, 0.97), green (0, 0.52)-
(1, 0.81), blue (0, 0)-(1, 0.81), all straight lines, gives gold letters over dark areas and dark rust over light ones.
Saturation and the other basic adjustments are separate features (not decoded); a look made of curves alone follows
the formula exactly.

Verified 2026-10-28: the formula reproduced the hue of a hand-made inverted look in an exported video (median hue
error 4 degrees, exported frame against its raw footage, on the pixels inside the letters; the rest of the error was
that look's saturation and light adjustments). A script-built project with the gold/rust curves above was opened in
CapCut and kept as it was (colour seen, not measured).
