"""A proof card from a real article screenshot: parts cropped as captured (outlet header, headline, the sentence with
the claim) stacked on a white rounded card with a soft shadow, and a highlighter (multiply yellow) sweeping over the
key phrase. Nothing is retyped. How to capture and place it: ../reference/proof-cards.md

    python proof_card.py SHOT.png OUT --part 24,18,470,104 --part 24,430,1000,478 --part 24,1146,1420,1316 \\
                         --mark 550,1210,1254,1256

Boxes are x0,y0,x1,y1 in screenshot pixels; a divider follows the first part; --mark lies inside one part.
Writes OUT_0.png (no highlight) .. OUT_3.png (full highlight) and OUT.json with the sizes placing needs.
"""
import argparse, json
from PIL import Image, ImageChops, ImageDraw, ImageFilter

YELLOW = (255, 222, 60)
PAD, GAP, R, MARGIN = 44, 24, 30, 60


def trim_right(im):
    """Cut the empty white space right of the text."""
    box = im.convert("L").point(lambda v: 255 if v < 200 else 0).getbbox()
    return im.crop((0, 0, min(im.width, box[2] + 8), im.height)) if box else im


def card(shot, parts, mark, out):
    full = Image.open(shot).convert("RGB")
    crops = [trim_right(full.crop(b)) for b in parts]
    hl = next(i for i, b in enumerate(parts) if b[0] <= mark[0] and b[1] <= mark[1] and mark[2] <= b[2] and mark[3] <= b[3])
    cw = max(c.width for c in crops) + 2 * PAD
    ch = sum(c.height for c in crops) + GAP * (len(crops) - 1) + 2 * PAD + 14     # +14 for the divider
    places, y = [], PAD
    for i, c in enumerate(crops):
        places.append((PAD, y))
        y += c.height + GAP + (14 if i == 0 else 0)
    for step in range(4):
        im = Image.new("RGB", (cw, ch), "white")
        for i, (c, xy) in enumerate(zip(crops, places)):
            if i == hl and step:
                ox, oy = parts[i][:2]
                x0 = mark[0] - ox
                mask = Image.new("L", c.size, 0)
                ImageDraw.Draw(mask).rounded_rectangle((x0 - 6, mark[1] - oy - 2, x0 + (mark[2] - mark[0]) * step / 3 + 6,
                                                        mark[3] - oy + 2), radius=10, fill=255)
                c = Image.composite(ImageChops.multiply(c, Image.new("RGB", c.size, YELLOW)), c, mask)
            im.paste(c, xy)
        dy = places[1][1] - GAP // 2 - 7 if len(places) > 1 else ch
        ImageDraw.Draw(im).line((PAD, dy, cw - PAD, dy), fill=(225, 225, 225), width=3)
        res = Image.new("RGBA", (cw + 2 * MARGIN, ch + 2 * MARGIN), (0, 0, 0, 0))    # rounded card, soft shadow below
        sh = Image.new("L", res.size, 0)
        ImageDraw.Draw(sh).rounded_rectangle((MARGIN, MARGIN + 16, MARGIN + cw, MARGIN + ch + 16), radius=R, fill=110)
        res.paste(Image.new("RGBA", res.size, (0, 0, 0, 255)), (0, 0), sh.filter(ImageFilter.GaussianBlur(26)))
        cm = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(cm).rounded_rectangle((0, 0, cw - 1, ch - 1), radius=R, fill=255)
        res.paste(im, (MARGIN, MARGIN), cm)
        res.save(f"{out}_{step}.png")
    meta = {"w": res.width, "h": res.height, "card_w": cw, "card_h": ch, "margin": MARGIN}
    json.dump(meta, open(f"{out}.json", "w"))
    return meta


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("shot"); a.add_argument("out")
    a.add_argument("--part", action="append", required=True); a.add_argument("--mark", required=True)
    a = a.parse_args()
    box = lambda s: tuple(int(v) for v in s.split(","))
    print(card(a.shot, [box(p) for p in a.part], box(a.mark), a.out))
