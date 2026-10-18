"""Single-word inverted captions for a whole CapCut timeline. Method: ../reference/inverted-captions.md

    ~/.claude/capcut/.venv/bin/python inverted_captions.py "1017" "1017 inverted"

The source project needs one finished inverted word on an adjust track (adjustment layer, luma curve flipped,
Text mask). That word is the style: font, size, position. It is cloned once per spoken word into a copy of the
project; the source project is never touched.
"""
import copy, re, subprocess, sys, tempfile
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


def build(src, name):
    dst = capcut.copy_project(src, name)
    d = capcut.load(dst)
    wav = tempfile.mktemp(suffix=".wav")
    timeline_audio(d, wav)
    words = timings(transcribe(wav), d["duration"] / 1e6)

    track = next(t for t in d["tracks"] if t["type"] == "adjust" and t["segments"])
    tpl = track["segments"][0]
    mats = {x["id"]: (k, x) for k, v in d["materials"].items() for x in v}
    tpl_mats = [copy.deepcopy(mats[r]) for r in [tpl["material_id"]] + tpl["extra_material_refs"]]
    assert any(x.get("resource_type") == "text" for _, x in tpl_mats), "first adjust segment has no Text mask"
    for s in track["segments"]:                # drop the old caption words and their materials
        for r in [s["material_id"]] + s["extra_material_refs"]:
            k, x = mats[r]
            d["materials"][k].remove(x)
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
    dst, words = build(sys.argv[1], sys.argv[2])
    print(f"{len(words)} words -> {dst}")
    print(" ".join(w for w, _, _ in words))
