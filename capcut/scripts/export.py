"""Export a saved CapCut project to a finished video with ffmpeg, straight from its draft_info.json, without CapCut.

    python3 export.py "Project name" OUT.mp4 [--scale 2] [--fps 30] [--no-reveal]

--scale 2 renders a 1080x1920 canvas at 2160x3840. Output: H.264 yuv420p (bt709) + AAC, then OUT is shown in Finder.
The project is only read, never written.

Renders: video/photo tracks in track order (material crop, clip scale/position/alpha, timing, source in-point),
text tracks (font, size, colour, letter and line spacing, centred lines, line wrap, shadow, "Fade In"), adjustment
layers (brightness, saturation, shadows, temperature; fitted to one CapCut export, see GRADE) and all sound (mixdown.py).
Anything else (keyframes, masks, transitions, effects, filters, other animations, compound clips, speed, stickers,
...) stops the export with a list of what was found. Format notes: ../reference/format.md
"""
import argparse, json, math, os, re, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mixdown
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft")
HELPERS = {"speeds", "placeholder_infos", "canvases", "sound_channel_mappings", "material_colors", "vocal_separations",
           "loudnesses", "material_animations"}            # refs every segment carries; checked where they matter
GRADE = ("brightness", "saturation", "shadow", "temperature")
# HLG (iPhone HDR) -> SDR as CapCut's export showed it (2026-11-02, "Ryan ankles grid v3"): HLG inverse OETF to
# linear (HLG 1.0 = SDR white, no tone mapping), bt2020 -> bt709 primaries in linear light, plain 2.4 gamma back.
# ffmpeg's own HLG conversion (scale out_transfer) clips everything above HDR reference white; CapCut keeps it.
# ponytail: PQ footage is not handled (it would render too dark and flat).
HLG_LIN = "if(lte(val/maxval,0.5),pow(val/maxval,2)/3,(exp((val/maxval-0.55991073)/0.17883277)+0.28466892)/12)*maxval"
BT2020_TO_709 = "1.6605:-0.5876:-0.0728:0:-0.1246:1.1329:-0.0083:0:-0.0182:-0.1006:1.1187"
# Grade constants, fitted on the same export (one grade, so each slider's scale is a guess until a second export)
K_BRIGHT, K_SHADOW, K_SAT, K_TEMP = 40, 32, 2.25, 0.2
# text shadow, fitted on the same export: CapCut draws it darker and wider than the stored numbers suggest
SH_ALPHA, SH_DIST, SH_BLUR = 1.34, 0.0387, 0.182    # x shadow_alpha; em per shadow_distance; em per shadow_smoothing
TRACK = 0.007     # em CapCut adds between letters on top of letter_spacing (lines were ~1 % wider than PIL's)


def crop(m):
    """The material's crop as (x0, y0, x1, y1), corners 0..1 of the source."""
    c = m.get("crop") or {}
    return tuple(c.get(k, v) for k, v in (("upper_left_x", 0), ("upper_left_y", 0), ("lower_right_x", 1), ("lower_right_y", 1)))


def box(seg, m, W, H):
    """Size and top-left corner of a cropped picture on a W x H canvas, px (clip.scale 1 = fitted, format.md)."""
    x0, y0, x1, y1 = crop(m)
    w, h = m["width"] * (x1 - x0), m["height"] * (y1 - y0)
    sc, tr = seg["clip"]["scale"]["x"], seg["clip"]["transform"]
    fit = min(W / w, H / h)
    wd, hd = sc * w * fit, sc * h * fit
    return wd, hd, W / 2 * (1 + tr["x"]) - wd / 2, H / 2 * (1 - tr["y"]) - hd / 2


def typo(font):
    """(sTypoAscender, sTypoDescender) / unitsPerEm from the font's OS/2 table (as capcut.typo_height)."""
    b = open(font, "rb").read()
    o = struct.unpack(">I", b[12:16])[0] if b[:4] == b"ttcf" else 0
    n = struct.unpack(">H", b[o + 4:o + 6])[0]
    tab = {b[o + 12 + 16 * i:o + 16 + 16 * i]: struct.unpack(">I", b[o + 20 + 16 * i:o + 24 + 16 * i])[0] for i in range(n)}
    asc, desc = struct.unpack(">hh", b[tab[b"OS/2"] + 68:tab[b"OS/2"] + 72])
    upm = struct.unpack(">H", b[tab[b"head"] + 18:tab[b"head"] + 20])[0]
    return asc / upm, desc / upm


def text_layout(text, font, size, scale, W, letter=0.0, line=0.0, max_width=0.82):
    """Lines with their left x (from the centre) and baseline y (from the block's centre), and the em, px.
    em = 0.00573 x canvas width x size x clip.scale / typo height (format.md); a line wider than max_width x W
    before clip.scale wraps at a space; line pitch = (typo height + line_spacing) em; lines centred."""
    asc, desc = typo(font)
    th = asc - desc
    em = 0.00573 * W * size * scale / th
    f = ImageFont.truetype(font, em)
    width = lambda s: f.getlength(s) + letter * em * max(len(s) - 1, 0)
    lines = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):          # ponytail: greedy wrap at spaces only, like CapCut for Latin text
            if cur and width(cur + " " + word) / scale > max_width * W:
                lines.append(cur)
                cur = word
            else:
                cur = f"{cur} {word}" if cur else word
        lines.append(cur)
    top = -(len(lines) * th + (len(lines) - 1) * line) * em / 2
    return em, [(s, -width(s) / 2, top + (asc + i * (th + line)) * em) for i, s in enumerate(lines)]


def text_image(seg, m, font, W, H):
    """Transparent RGBA image of one text segment and its top-left corner on the canvas."""
    st = json.loads(m["content"])["styles"][0]
    ls = m.get("letter_spacing", 0) + TRACK
    em, lines = text_layout(json.loads(m["content"])["text"], font, st["size"], seg["clip"]["scale"]["x"], W,
                            ls, m.get("line_spacing", 0), m.get("line_max_width", 0.82))
    f = ImageFont.truetype(font, em)
    pad = round(2 * em)
    x_l = min(x for _, x, _ in lines)
    w = round(-2 * x_l) + 2 * pad
    h = round(lines[-1][2] - lines[0][2] + 2 * em) + 2 * pad
    ox, oy = pad - x_l, pad + em - lines[0][2]          # image px of the block centre
    mask = Image.new("L", (w, h))
    d = ImageDraw.Draw(mask)
    for s, x, y in lines:
        for i, ch in enumerate(s):                     # per character for letter spacing; prefix keeps kerning
            d.text((ox + x + f.getlength(s[:i]) + i * ls * em, oy + y), ch, font=f, fill=255, anchor="ls")
    rgb = tuple(round(v * 255) for v in st.get("fill", {}).get("content", {}).get("solid", {}).get("color", [1, 1, 1]))
    alpha = seg["clip"].get("alpha", 1) * m.get("text_alpha", 1)
    img = Image.new("RGBA", (w, h))
    if m.get("has_shadow"):
        dist, ang = m["shadow_distance"] * SH_DIST * em, math.radians(m["shadow_angle"])
        sh = ImageChops.offset(mask.filter(ImageFilter.GaussianBlur(m["shadow_smoothing"] * SH_BLUR * em)),
                               round(dist * math.cos(ang)), round(-dist * math.sin(ang)))
        a = min(1, m["shadow_alpha"] * SH_ALPHA)
        img = Image.composite(Image.new("RGBA", (w, h), m["shadow_color"]), img, sh.point(lambda v: round(v * a)))
    img = Image.alpha_composite(img, Image.merge("RGBA", (*Image.new("RGB", (w, h), rgb).split(), mask)))
    if alpha < 1:
        img.putalpha(img.getchannel("A").point(lambda v: round(v * alpha)))
    tr = seg["clip"]["transform"]
    return img, round(W / 2 * (1 + tr["x"]) - ox), round(H / 2 * (1 - tr["y"]) - oy)


def grade(effects, en):
    """ffmpeg filters for an adjustment layer's brightness / saturation / shadow / temperature (stored = UI / 50),
    active while the expression en is true."""
    b, s, sh, t = (effects.get(k, 0) for k in GRADE)
    lut = f"clip(val+{b * K_BRIGHT:.3f}+{sh * K_SHADOW:.3f}*pow(1-val/255,2),0,255)"
    r, bl = 1 + t * K_TEMP, 1 - t * K_TEMP              # temperature < 0 = cooler: less red, more blue
    k = 1 + s * K_SAT                                  # saturation: push away from bt709 luma
    l = (0.2126, 0.7152, 0.0722)
    row = lambda g, i: ":".join(f"{g * ((k if j == i else 0) + (1 - k) * l[j]):.4f}" for j in range(3))
    return f"lutrgb=r='{lut}':g='{lut}':b='{lut}':enable='{en}',colorchannelmixer={row(r, 0)}:0:{row(1, 1)}:0:{row(bl, 2)}:enable='{en}'"


def check(d, mats, kinds):
    """Everything in the project this exporter cannot render, as readable lines."""
    bad = []
    for t in d["tracks"]:
        if t["type"] not in ("video", "text", "adjust", "audio"):
            bad.append(f"{t['type']} track ({len(t['segments'])} segments)")
            continue
        for s in t["segments"]:
            at = f"{t['type']} at {s['target_timerange']['start'] / 1e6:.2f}s"
            c = s.get("clip") or {}
            if s.get("common_keyframes"):
                bad.append(f"keyframes ({at})")
            if s.get("speed", 1) != 1 or s.get("reverse"):
                bad.append(f"speed {s.get('speed')}{' reversed' if s.get('reverse') else ''} ({at})")
            if c.get("rotation") or any((c.get("flip") or {}).values()) or (c and c["scale"]["x"] != c["scale"]["y"]):
                bad.append(f"rotation / flip / uneven scale ({at})")
            k, m = kinds.get(s["material_id"]), mats.get(s["material_id"], {})
            if t["type"] == "video" and (k != "videos" or m.get("type") not in ("video", "photo")):
                bad.append(f"compound clip or other non-media piece: {k} {m.get('type')} ({at})")
            if t["type"] == "text":
                c = json.loads(m["content"])
                st = {json.dumps({x: y for x, y in v.items() if x != "range"}, sort_keys=True) for v in c["styles"]}
                if len(st) > 1:
                    bad.append(f"text with mixed styles '{c['text']}'")
                if any(x not in ("fill", "font", "range", "shadows", "size", "useLetterColor") for v in c["styles"] for x in v) or \
                        m.get("background_color") or m.get("border_color") or m.get("alignment", 1) != 1 or m.get("typesetting"):
                    bad.append(f"text stroke / background / bold / alignment / vertical: '{c['text']}'")
            for r in s["extra_material_refs"]:
                k, x = kinds.get(r), mats.get(r, {})
                if k == "material_animations":
                    bad += [f"animation {a.get('name')} ({at})" for a in x.get("animations", [])
                            if not (t["type"] == "text" and a.get("name") == "Fade In" and a.get("type") == "in")]
                elif k == "speeds" and (x.get("speed", 1) != 1 or x.get("curve_speed")):
                    bad.append(f"speed ({at})")
                elif k in HELPERS or (k == "effects" and t["type"] == "adjust" and x.get("type") in GRADE) or \
                        (k == "hsl" and not (x.get("hue") or x.get("saturation") or x.get("lightness"))):
                    continue
                elif k not in ("speeds",):
                    bad.append(f"{k} {x.get('name') or x.get('type') or ''} ({at})".replace("  ", " "))
    return bad


def main(name, out, scale=2, fps=30, reveal=True):
    folder = f"{ROOT}/{name}"
    d = json.load(open(f"{folder}/draft_info.json", encoding="utf-8"))
    mats, kinds = {}, {}
    for k, v in d["materials"].items():
        for m in v if isinstance(v, list) else []:
            if isinstance(m, dict) and "id" in m:
                mats[m["id"]], kinds[m["id"]] = m, k
    bad = check(d, mats, kinds)
    if bad:
        sys.exit("Not supported by export.py, nothing rendered:\n  " + "\n  ".join(sorted(set(bad))))
    path = lambda p: re.sub(r"##_draftpath_placeholder_[^#]+_##", folder, p or "")
    W, H = round(d["canvas_config"]["width"] * scale), round(d["canvas_config"]["height"] * scale)
    total = d["duration"] / 1e6
    tmp = tempfile.mkdtemp()
    args, fc, n, last = [], f"color=c=black:s={W}x{H}:r={fps}:d={total:.6f},format=gbrp[base];", 0, "base"
    hlg = {}

    def layer(chain, x, y, a, du):                    # add input n with its filter chain, overlaid at x, y for a..a+du s
        nonlocal fc, n, last                          # in whole frames: 4.233333 s x 30 must land on frame 127, not 126
        fc += f"[{n}:v]{chain},trim=end_frame={round(du * fps)},setpts=PTS-STARTPTS+{round(a * fps)}/({fps}*TB)[i{n}];[{last}][i{n}]overlay={x}:{y}:eof_action=pass:format=gbrp[l{n}];"
        last, n = f"l{n}", n + 1

    for t in d["tracks"]:
        for s in t["segments"]:
            a, du = s["target_timerange"]["start"] / 1e6, s["target_timerange"]["duration"] / 1e6
            if t["type"] == "video":
                m = mats[s["material_id"]]
                p = path(m["path"])
                if not os.path.exists(p):
                    sys.exit(f"missing media: {p}")
                if m["type"] == "photo":
                    args += ["-loop", "1", "-framerate", str(fps), "-t", f"{du + 1:.6f}", "-i", p]
                else:
                    args += ["-ss", f"{s['source_timerange']['start'] / 1e6:.6f}", "-t", f"{du + 1:.6f}", "-i", p]
                if p not in hlg:
                    hlg[p] = "arib-std-b67" in subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                                               "stream=color_transfer", "-of", "csv=p=0", p], capture_output=True, text=True).stdout
                x0, y0, x1, y1 = crop(m)
                wd, hd, bx, by = box(s, m, W, H)
                cw, ch = m["width"] * (x1 - x0), m["height"] * (y1 - y0)
                chain = (f"fps={fps},tpad=stop_mode=clone:stop_duration=1," if m["type"] == "video" else "") + \
                    f"crop={cw:.0f}:{ch:.0f}:{m['width'] * x0:.0f}:{m['height'] * y0:.0f}," \
                    f"scale={round(wd)}:{round(hd)}:flags=bilinear"
                if hlg[p]:
                    g24 = "pow(val/maxval,1/2.4)*maxval"
                    chain += f",format=gbrp16le,lutrgb=r='{HLG_LIN}':g='{HLG_LIN}':b='{HLG_LIN}',colorchannelmixer={BT2020_TO_709}," \
                             f"lutrgb=r='{g24}':g='{g24}':b='{g24}'"
                chain += ",format=gbrap"
                if s["clip"].get("alpha", 1) < 1:
                    chain += f",colorchannelmixer=aa={s['clip']['alpha']}"
                layer(chain, round(bx), round(by), a, du)
            elif t["type"] == "adjust":
                eff = {mats[r]["type"]: mats[r]["value"] for r in s["extra_material_refs"] if kinds[r] == "effects"}
                g = f"g{len(fc)}"                      # unique label
                fc += f"[{last}]{grade(eff, f'between(t,{a:.6f},{a + du:.6f})')}[{g}];"
                last = g
            elif t["type"] == "text":
                m = mats[s["material_id"]]
                font = path(json.loads(m["content"])["styles"][0]["font"]["path"])
                if not os.path.exists(font):
                    sys.exit(f"missing font: {font}")
                img, x, y = text_image(s, m, font, W, H)
                png = f"{tmp}/text{n}.png"
                img.save(png)
                args += ["-loop", "1", "-framerate", str(fps), "-t", f"{du + 1:.6f}", "-i", png]
                chain = "format=rgba"
                for an in (an for r in s["extra_material_refs"] if kinds[r] == "material_animations" for an in mats[r]["animations"]):
                    a0, ad = an["start"] / 1e6, an["duration"] / 1e6     # Fade In: ease-out, 1 - (1 - t)^2 (measured)
                    chain += f",geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='alpha(X,Y)*(1-pow(1-clip((T-{a0:.6f})/{ad:.6f},0,1),2))'" \
                             f":enable='lte(t,{a0 + ad:.6f})'"
                layer(chain, x, y, a, du)
    st = mixdown.stems(d, folder)
    pieces = [x for v in st.values() for x in v]
    if pieces:
        mixdown.render(pieces, d["duration"], f"{tmp}/sound.wav")
        args += ["-i", f"{tmp}/sound.wav"]
    else:
        args += ["-f", "lavfi", "-t", f"{total:.6f}", "-i", "anullsrc=r=48000:cl=stereo"]
    fc += f"[{last}]scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[v]"
    open(f"{tmp}/graph.txt", "w").write(fc)
    subprocess.run(["ffmpeg", "-v", "error", "-stats", "-y", *args, "-filter_complex_script", f"{tmp}/graph.txt",
                    "-map", "[v]", "-map", f"{n}:a", "-t", f"{total:.6f}", "-r", str(fps),
                    "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
                    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
                    "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out], check=True)
    print(out)
    if reveal:
        subprocess.run(["open", "-R", out])

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("name")
    ap.add_argument("out")
    ap.add_argument("--scale", type=float, default=2)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--no-reveal", action="store_true")
    a = ap.parse_args()
    main(a.name, os.path.abspath(a.out), a.scale, a.fps, not a.no_reveal)
