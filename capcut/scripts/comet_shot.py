"""A screenshot of a Perplexity Comet answer (dark mode) as Shottr saves it, with Shottr's yellow highlighter.

    python3 comet_shot.py out.png answer.txt [--w 450]

answer.txt, one block per line:
    plain line            a paragraph
    - text                a bullet
    ## text               a heading ("What it found")
    **bold**              bold run (Perplexity bolds the key fact)
    ==phrase==            Shottr highlight (H) over the phrase, may run over line ends
    [[pubmed.ncbi.nlm.nih +1]]   source chip; the domain fades out at the end like Comet's, "+N" optional

Measured 2026-11-15 from Ben's SOP recording (Shottr 454x189 pt crop of a Comet answer, native pixels): background
#15171b, text #dbdee3 (Perplexity's own dark tokens, weights 350/650), line 26 px for 16 px Curious Serif (Perplexity's pplxSerif), chips Curious Mono on #27292d,
highlighter = yellow in screen blend (dark -> olive #6d7019, white text stays white), band ~20 px of the 26 px line,
rounded ends. Fonts: ~/.claude/capcut/fonts/comet/ (downloaded from Perplexity's CDN on first use, never committed).
Rendered by headless Google Chrome at 2x, so the PNG is 2 px per CSS px like a Retina Shottr capture.
"""
import html, os, re, subprocess, sys, tempfile, urllib.request

FONTS = os.path.expanduser("~/.claude/capcut/fonts/comet")
CDN = "https://frontend-cdn.perplexity.ai/_agi_assets/fonts/"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SVG = '<svg viewBox="0 0 24 24">{}</svg>'
SCHOOL = SVG.format('<path d="M22 9l-10-4-10 4 10 4 10-4v6"/><path d="M6 10.6v5.4a6 3 0 0 0 12 0v-5.4"/>')   # tabler "school": academic sources
WORLD = SVG.format('<circle cx="12" cy="12" r="9"/><path d="M3.6 9h16.8M3.6 15h16.8M11.5 3a17 17 0 0 0 0 18M12.5 3a17 17 0 0 1 0 18"/>')
BG = (21, 23, 27)                                   # Perplexity --odin-dark-100 #15171b


def fonts():
    os.makedirs(FONTS, exist_ok=True)
    for f in ("Curious-Serif-1.002-VF", "Curious-Mono-1.002-VF"):
        p = f"{FONTS}/{f}.woff2"
        if not os.path.exists(p):
            urllib.request.urlretrieve(CDN + f + ".woff2", p)


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"==(.+?)==", r'<mark>\1</mark>', s)
    def chip(m):
        dom, _, more = m.group(1).strip().partition(" ")
        icon = SCHOOL if re.search(r"pubmed|nih|\.gov|\.edu|journal|doi|springer|wiley|sciencedirect|nature|mdpi|frontiersin", dom) else WORLD
        return f'<span class="chip">{icon}<span class="dom">{dom}</span>{f"<span class=more>{more}</span>" if more else ""}</span>'
    s = re.sub(r"\[\[(.+?)\]\]", chip, s)
    return re.sub(r"(\S+)\s*(<span class=\"chip\">.*?</span></span>)", r'<span class="nw">\1\2</span>', s)   # chip sticks to the last word, like Comet's nbsp


def page(lines, w):
    body, ul = [], False
    for ln in (l.rstrip() for l in lines):
        if not ln.strip():
            continue
        bullet = ln.startswith("- ")
        if bullet != ul:
            body.append("<ul>" if bullet else "</ul>")
            ul = bullet
        if bullet:
            body.append(f"<li>{inline(ln[2:])}</li>")
        elif ln.startswith("## "):
            body.append(f"<h2>{inline(ln[3:])}</h2>")
        else:
            body.append(f"<p>{inline(ln)}</p>")
    if ul:
        body.append("</ul>")
    return f"""<!doctype html><meta charset=utf-8><style>
@font-face{{font-family:S;src:url(file://{FONTS}/Curious-Serif-1.002-VF.woff2);font-weight:300 900;font-stretch:75% 100%}}
@font-face{{font-family:M;src:url(file://{FONTS}/Curious-Mono-1.002-VF.woff2);font-weight:300 900}}
html,body{{margin:0;background:rgb{BG}}}
#a{{width:{w}px;padding:2px 5px 6px;font:400 16px/26px S;font-stretch:98%;color:#dbdee3;-webkit-font-smoothing:antialiased}}
p{{margin:0 0 5px}} b{{font-weight:700}}
h2{{font:500 18px/28px S;margin:6px 0 6px}}
ul{{margin:0 0 8px;padding-left:26px}} li{{margin:0 0 4px;padding-left:4px}}
mark{{color:inherit;background:rgb(255,255,0,.37);mix-blend-mode:screen;border-radius:7px;padding:1px 2px 1px 2px;
  margin-left:-2px;-webkit-box-decoration-break:clone;box-decoration-break:clone}}
.chip{{display:inline-flex;align-items:center;gap:4px;height:16px;padding:0 6px;margin-left:5px;border-radius:5px;
  background:#27292d;font:500 10.5px/16px M;color:rgb(219,222,227,.8);vertical-align:1px;white-space:nowrap}}
.chip svg{{width:11px;height:11px;stroke:rgb(219,222,227,.75);stroke-width:1.75;fill:none;stroke-linecap:round;stroke-linejoin:round}}
.dom{{max-width:118px;overflow:hidden;-webkit-mask-image:linear-gradient(90deg,#000 80%,transparent)}}
.nw{{white-space:nowrap}} .more{{color:#8e9094;margin-left:2px}}
</style><div id=a>{''.join(body)}</div>"""


def main(out, src, w=450):
    fonts()
    with tempfile.TemporaryDirectory() as t:
        open(f"{t}/a.html", "w").write(page(open(src).read().splitlines(), w))
        subprocess.run([CHROME, "--headless", "--hide-scrollbars", "--force-device-scale-factor=2", f"--window-size={w + 10},1600",
                        "--default-background-color=15171bff", f"--screenshot={t}/s.png", f"file://{t}/a.html"],
                       check=True, capture_output=True)
        from PIL import Image
        im = Image.open(f"{t}/s.png").convert("RGB")
        px, (W, H) = im.load(), im.size
        y = H - 1                                   # trim the empty window below the answer
        while y > 0 and all(abs(px[x, y][i] - BG[i]) < 4 for x in range(0, W, 3) for i in range(3)):
            y -= 1
        im.crop((0, 0, W, min(H, y + 14))).save(out)
    print(out, Image.open(out).size)


if __name__ == "__main__":
    a = sys.argv[1:]
    w = int(a[a.index("--w") + 1]) if "--w" in a else 450
    main(a[0], a[1], w)
