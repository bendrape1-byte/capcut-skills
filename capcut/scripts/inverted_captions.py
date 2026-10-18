"""Single-word inverted captions for a whole CapCut timeline. Method: ../reference/inverted-captions.md

    ~/.claude/capcut/.venv/bin/python inverted_captions.py "1017" "1017 inverted"
    ... inverted_captions.py "1017 inverted" "1017 v2" --restyle --template METACOGNITION --split METACOGNITION=4

The source project needs one finished inverted word on an adjust track (adjustment layer, luma curve flipped,
Text mask). That word is the style: font, size, position, every adjustment on it. It is cloned once per spoken
word into a copy of the project; the source project is never touched.
  --template WORD   style from the first caption reading WORD (default: the first caption)
  --restyle         keep the words and timings already on the adjust track instead of transcribing again
  --split WORD=N    show WORD as two captions, cut after N letters with a hyphen (repeatable)
"""
import argparse, copy, re, subprocess, tempfile
import capcut

GAP = 0.6    # pause longer than this (s): the word leaves the screen instead of holding until the next one
HOLD = 0.2   # how long a word stays after it is spoken when a pause follows
FIT = 8      # longest word (letters) that fits at the template's size; longer words shrink. Measured on 1017:
             # 9-letter PARROTING already touched both edges of a 16:9 frame. Raise for a smaller template word.


def timeline_audio(d, wav):
    """The main track's cuts, concatenated, as 16 kHz mono. Word times then equal timeline times."""
    segs = next(t for t in d["tracks"] if t["type"] == "video")["segments"]
    paths = {v["id"]: v["path"] for v in d["materials"]["videos"]}
    assert len({paths[s["material_id"]] for s in segs}) == 1 and all(s["speed"] == 1 for s in segs), \
        "ponytail: one source file at 1x only; mixed sources/speeds need per-segment inputs"
    parts = [f"[0:a]atrim={s['source_timerange']['start']/1e6}:"
             f"{(s['source_timerange']['start']+s['source_timerange']['duration'])/1e6},asetpts=PTS-STARTPTS[a{i}]"
             for i, s in enumerate(segs)]
    fc = ";".join(parts) + ";" + "".join(f"[a{i}]" for i in range(len(segs))) + f"concat=n={len(segs)}:v=0:a=1[o]"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", paths[segs[0]["material_id"]], "-filter_complex", fc,
                    "-map", "[o]", "-ac", "1", "-ar", "16000", wav], check=True)


def transcribe(wav):
    import mlx_whisper
    r = mlx_whisper.transcribe(wav, path_or_hf_repo="mlx-community/whisper-large-v3-turbo", word_timestamps=True)
    return [(w["word"], w["start"], w["end"]) for s in r["segments"] for w in s["words"]]


def timings(words, total):
    """[(TEXT, start_us, end_us)]: upper case, no punctuation, frame-aligned, back to back unless there is a pause."""
    words = [(re.sub(r"[^\w'%-]", "", w).upper(), s, e) for w, s, e in words]
    words = [w for w in words if w[0]]
    out = []
    for i, (text, s, e) in enumerate(words):
        nxt = words[i + 1][1] if i + 1 < len(words) else total
        end = nxt if nxt - e < GAP else e + HOLD
        out.append([text, capcut.us(s), capcut.us(min(end, total))])
    for a, b in zip(out, out[1:]):              # no overlaps after rounding, at least one frame each
        a[2] = min(a[2], b[1])
    return [(t, s, e) for t, s, e in out if e > s]


def split(words, cuts):
    """META- / COGNITION: one word becomes two captions, time shared by letter count, at least a frame each."""
    out = []
    for text, s, e in words:
        n = cuts.get(text)
        if not n:
            out.append((text, s, e))
            continue
        mid = max(s + capcut.us(1 / capcut.FPS), min(e - capcut.us(1 / capcut.FPS), s + capcut.us((e - s) / 1e6 * n / len(text))))
        out += [(text[:n] + "-", s, mid), (text[n:], mid, e)]
    return out


def build(src, name, template=None, restyle=False, cuts=None):
    dst = capcut.copy_project(src, name)
    d = capcut.load(dst)
    track = next(t for t in d["tracks"] if t["type"] == "adjust" and t["segments"])
    mats = {x["id"]: (k, x) for k, v in d["materials"].items() for x in v}
    text_of = lambda seg: next((mats[r][1]["text_config"]["content"] for r in seg["extra_material_refs"]
                                if mats[r][1].get("resource_type") == "text"), None)
    tpl = next(s for s in track["segments"] if template in (None, text_of(s)))
    tpl_mats = [copy.deepcopy(mats[r]) for r in [tpl["material_id"]] + tpl["extra_material_refs"]]
    tpl_text = text_of(tpl)
    assert tpl_text, "template caption has no Text mask"
    for _, x in tpl_mats:                      # undo the long-word shrink the template word itself got
        if x.get("resource_type") == "text":
            f = min(1.0, FIT / len(tpl_text))
            x["text_config"]["scale"] /= f
            x["config"]["width"] /= f
            x["config"]["height"] /= f

    if restyle:
        words = [(text_of(s), s["target_timerange"]["start"], s["target_timerange"]["start"] + s["target_timerange"]["duration"])
                 for s in track["segments"]]
    else:
        wav = tempfile.mktemp(suffix=".wav")
        timeline_audio(d, wav)
        words = timings(transcribe(wav), d["duration"] / 1e6)
    words = split(words, cuts or {})

    old = {r for s in track["segments"] for r in [s["material_id"]] + s["extra_material_refs"]}
    for k in d["materials"]:                   # drop the old caption words and their materials
        d["materials"][k] = [x for x in d["materials"][k] if x.get("id") not in old]
    track["segments"] = []
    for text, s, e in words:
        seg = copy.deepcopy(tpl)
        seg["id"] = capcut.new_id()
        seg["target_timerange"] = {"start": s, "duration": e - s}
        ids = []
        for k, x in tpl_mats:
            x = copy.deepcopy(x)
            x["id"] = capcut.new_id()
            if x.get("resource_type") == "text":
                x["text_config"]["content"] = text
                f = min(1.0, FIT / len(text))
                x["text_config"]["scale"] *= f
                x["config"]["width"] *= f
                x["config"]["height"] *= f
            d["materials"][k].append(x)
            ids.append(x["id"])
        seg["material_id"], seg["extra_material_refs"] = ids[0], ids[1:]
        track["segments"].append(seg)
    capcut.save(dst, d)
    return dst, words


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("src"); a.add_argument("name"); a.add_argument("--template"); a.add_argument("--restyle", action="store_true")
    a.add_argument("--split", action="append", default=[])
    a = a.parse_args()
    cuts = {w.upper(): int(n) for w, n in (x.split("=") for x in a.split)}
    dst, words = build(a.src, a.name, a.template, a.restyle, cuts)
    print(f"{len(words)} words -> {dst}")
    print(" ".join(w for w, _, _ in words))
