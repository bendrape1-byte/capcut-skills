# Proof cards

A pop-up of the real article behind a claim in the video ("over 200,000 ... every year"): the outlet's header, the
headline and the sentence with the number, cropped from a screenshot of the live page, with a highlighter sweeping
over the number. Built 2026-10-30 for one video (three cards): checked in the file and in `render_preview.py`.
Seen in CapCut since, in part: a card made with steps 1-3 as a single PNG was placed by script on 2026-11-17; the
user kept it, gave it an animation of his own and exported the clip (2026-11-18). The four-step highlighter sweep
and the pop-in keyframes of step 4 are still unseen in CapCut.

## 1. Source

Search for the claim and open the article that states it. Prefer the outlet that did the reporting over a site
quoting it. Read the sentence: when the article says something narrower or older than the speaker (other group,
other year, other number), use it anyway only if it still backs the claim, and tell the user what differs.
Nothing on a card is retyped or invented; every part is a crop of the page as captured. Keep the URL.

## 2. Capture

```bash
node scripts/article_shot.js "<url>" shot.png '{"w": 720, "full": true, "phrases": ["200,000"], "sels": ["h1"]}'
```

Headless Chrome at 720 CSS px wide (a phone-width column, short lines that crop well), PNG at 2x. It prints each
phrase's boxes (one per text line, CSS px: double them for the PNG) and the fixed/sticky elements; hide cookie banners
and pop-ups with `"css": "<selector> {display: none !important}"` and capture again. A site that refuses headless
Chrome stays refused: pubmed.ncbi.nlm.nih.gov answers 403 (2026-11-17), so capture the paper's
pmc.ncbi.nlm.nih.gov page instead and say so; never work around a block. Needs Google Chrome and
playwright-core (`npm i -g playwright-core`, then `NODE_PATH=$(npm root -g)`, or `PLAYWRIGHT_CORE=<its folder>`).

## 3. Card

```bash
python3 scripts/proof_card.py shot.png card --part <outlet header> --part <headline> --part <sentence> --mark <phrase>
```

Boxes are `x0,y0,x1,y1` in PNG pixels: the header crop (logo or outlet name), the headline, the paragraph holding the
phrase, and the phrase box (from step 2, doubled, a few px of padding). Writes `card_0.png` .. `card_3.png`
(highlight none, 1/3, 2/3, full) and `card.json` (`w`, `h` of the PNG; `card_w`, `card_h` of the white card inside).
Look at `card_3.png` before using it: the highlight must sit exactly on the phrase.

## 4. Place

Four photo overlays back to back on one overlay track (format.md: Adding a video or image overlay; copy the PNGs
into the project folder, reset the crop):

- `card_0` from the card's in-point to the sweep, `card_1` .. `card_3` three frames each, `card_3` until the out-point.
  Compute the sweep bounds in whole frames (format.md: Short pieces in a row).
- Size: `fit = min(W / w, H / h)`, `S = card width in px / (card_w x fit)`; top edge at `top` (fraction of the height):
  `transform.y = 1 - 2 x top - card_h x fit x S / H`. One build used 1000 px wide on 1080x1920, top at 3.5 %, clear
  of the face.
- Pop in on `card_0`: `KFTypeScaleX` 0.72 S -> 1.04 S at 0.133 s -> S at 0.233 s, `KFTypeAlpha` 0 -> 1 over 0.1 s.
  Out on `card_3`: ScaleX S -> 0.9 S and Alpha 1 -> 0 over its last 0.1 s.
- A camera shutter or click about 0.25 s before the card, placed by its peak (SKILL.md: Sound effects).

## Comet screenshot (no live page)

Some presets show the claim as a Perplexity Comet answer screenshotted with Shottr instead of the article itself
(capcut-omar). `scripts/comet_shot.py out.png answer.txt` renders one: Comet's dark answer view at a narrow window
(450 CSS px column, PNG at 2x like a Retina capture), its own fonts (Curious Serif / Curious Mono from Perplexity's CDN,
kept in `~/.claude/capcut/fonts/comet/`, never committed) and colours (`--odin-dark-100` #15171b background,
`--odin-dark-1000` #dbdee3 text, read from Perplexity's CSS 2026-11-15), source chips that stick to the sentence and fade
their domain out, and Shottr's highlighter: yellow in screen blend, so the text under it stays white. Checked
2026-11-15 against a Shottr capture in Ben's screen recording: same line breaks, chip and marker positions, colours
within video-compression error. The text is written, not captured: check every number and source on the web first,
and keep it to what the source says.
