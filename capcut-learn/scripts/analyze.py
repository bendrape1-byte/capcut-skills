#!/usr/bin/env python3
"""Measure a finished video so Claude can take its edit apart (/capcut-learn).

    python analyze.py VIDEO OUTDIR               all of the below, into OUTDIR
    python analyze.py frame VIDEO T OUT.png [X Y W H]   one frame at full size; X Y W H crop in fractions
    python analyze.py pair A B OUTDIR T [T ...]  the same moments of two videos side by side (A left)

Run with ~/.claude/capcut/.venv/bin/python (Whisper lives there). One ffmpeg at a time, -threads 1.

OUTDIR gets:
  info.json        size, fps, duration
  changes.tsv      how much the picture changes at every frame (ffmpeg scdet score, 0-100)
  events.tsv       the frames where it jumps (cuts, B-roll in, flashes, some caption pops), with the word being spoken
  events_NN.png    a frame just after each event, numbered like events.tsv, 15 to a sheet
  words_NN.png     a frame 0.1 s into each spoken word, numbered like words.json: what the captions show per word
  every_1s_NN.png  one frame a second, for what changes slowly (keyframed zooms, fades, grade)
  spectrogram.png  the sound over time: speech, music (steady bands), hits (vertical lines)
  loudness.tsv     momentary loudness (LUFS) every 0.1 s
  words.json       Whisper word timestamps
"""
import json, re, subprocess, sys
from pathlib import Path

FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"
CHANGE = 1.0   # smallest peak listed as an event (see SKILL.md: tuned on a 9:16 ad, 2026-12-04)
GAP = 3        # frames: of two peaks closer than this, only the bigger one counts


def ff(*a, level="error"):
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-v", level, "-threads", "1", *a],
                          check=True, capture_output=True, text=True)


def info(v):
    o = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", v],
                                  capture_output=True, text=True, check=True).stdout)
    vs = next(s for s in o["streams"] if s["codec_type"] == "video")
    n, d = map(int, vs["avg_frame_rate"].split("/"))
    return {"w": vs["width"], "h": vs["height"], "fps": round(n / d, 3), "duration": float(o["format"]["duration"]),
            "audio": any(s["codec_type"] == "audio" for s in o["streams"])}


def scores(v):
    """[(frame, t, score)] for every frame."""
    err = ff("-i", v, "-an", "-vf", "scale=320:-2,scdet=threshold=100,metadata=print:key=lavfi.scd.score",
             "-f", "null", "-", level="info").stderr
    out, cur = [], None
    for line in err.splitlines():
        m = re.search(r"frame:(\d+)\s+pts:\S+\s+pts_time:([\d.]+)", line)
        if m:
            cur = (int(m[1]), float(m[2]))
        m = re.search(r"lavfi\.scd\.score=([\d.]+)", line)
        if m and cur:
            out.append((*cur, float(m[1])))
    return out


def events(sc):
    """Local peaks of the change score: cuts and smaller jumps."""
    ev = []
    for i in range(1, len(sc) - 1):
        f, t, s = sc[i]
        if s >= CHANGE and s >= sc[i - 1][2] and s >= sc[i + 1][2]:
            if ev and f - ev[-1][0] < GAP:
                if s > ev[-1][2]:
                    ev[-1] = sc[i]
                continue
            ev.append(sc[i])
    return ev


def sheets(v, frames, pattern, portrait):
    """Tile the given frame numbers into labelled sheets (index and time on each)."""
    cols, rows, scale = (5, 3, "-2:540") if portrait else (3, 5, "540:-2")
    sel = "+".join(f"eq(n\\,{f})" for f in frames)
    label = f"drawtext=fontfile={FONT}:text='%{{n}}  %{{pts\\:flt}}':x=8:y=8:fontsize=26:fontcolor=yellow:box=1:boxcolor=black@0.7"
    ff("-i", v, "-an", "-vf", f"select='{sel}',scale={scale},{label},tile={cols}x{rows}:padding=4",
       "-fps_mode", "vfr", pattern)


def word_at(words, t):
    w = [x for x in words if x["start"] <= t + 0.05]
    return w[-1]["word"].strip() if w and t <= w[-1]["end"] + 0.3 else ""


def analyze(v, out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    i = info(v); (out / "info.json").write_text(json.dumps(i, indent=1))
    sc = scores(v)
    (out / "changes.tsv").write_text("frame\tt\tscore\n" + "".join(f"{f}\t{t:.3f}\t{s:.2f}\n" for f, t, s in sc))

    words = []
    if i["audio"]:
        import mlx_whisper
        r = mlx_whisper.transcribe(v, path_or_hf_repo="mlx-community/whisper-large-v3-turbo", word_timestamps=True)
        words = [{"word": w["word"], "start": round(w["start"], 3), "end": round(w["end"], 3)}
                 for s in r["segments"] for w in s.get("words", [])]
        (out / "words.json").write_text(json.dumps(words, indent=0, ensure_ascii=False))
        ff("-i", v, "-lavfi", "showspectrumpic=s=1800x400:legend=1:scale=log", "-frames:v", "1", "-y",
           str(out / "spectrogram.png"))
        err = ff("-i", v, "-vn", "-af", "ebur128=framelog=verbose", "-f", "null", "-", level="verbose").stderr
        lu = re.findall(r"t:\s*([\d.]+)\s+TARGET.*?M:\s*(-?[\d.]+)", err)
        (out / "loudness.tsv").write_text("t\tM_LUFS\n" + "".join(f"{t}\t{m}\n" for t, m in lu))

    ev = events(sc)
    (out / "events.tsv").write_text("n\tframe\tt\tscore\tword\n" + "".join(
        f"{k}\t{f}\t{t:.3f}\t{s:.2f}\t{word_at(words, t)}\n"
        for k, (f, t, s) in enumerate(ev)))
    portrait = i["h"] > i["w"]
    last = sc[-1][0] if sc else 0
    if ev:  # 2 frames in, so a pop-in animation has started
        sheets(v, [min(f + 2, last) for f, _, _ in ev], str(out / "events_%02d.png"), portrait)
    if words:
        sheets(v, [min(round((w["start"] + 0.1) * i["fps"]), last) for w in words], str(out / "words_%02d.png"), portrait)
    step = max(1, round(i["fps"]))
    sheets(v, list(range(0, last + 1, step)), str(out / "every_1s_%02d.png"), portrait)
    print(f"{i['w']}x{i['h']} {i['fps']} fps {i['duration']:.2f} s | {len(ev)} events, "
          f"{len(words)} words -> {out}")


def frame(v, t, out, crop=None):
    vf = ["-vf", "crop=iw*{2}:ih*{3}:iw*{0}:ih*{1}".format(*crop)] if crop else []
    ff("-ss", str(t), "-i", v, "-frames:v", "1", *vf, "-y", out)


def pair(a, b, outdir, times):
    Path(outdir).mkdir(parents=True, exist_ok=True)
    for t in times:
        ff("-ss", t, "-i", a, "-ss", t, "-i", b, "-filter_complex",
           "[0:v]scale=-2:960[a];[1:v]scale=-2:960[b];[a][b]hstack", "-frames:v", "1", "-y",
           str(Path(outdir) / f"pair_{float(t):07.2f}.png"))


def demo():
    sc = [(0, 0, 0), (1, .03, 0.5), (2, .07, 40), (3, .1, 0.2), (4, .13, 2), (5, .17, 3), (6, .2, 0), (9, .3, 1.5), (10, .33, 0)]
    assert [e[0] for e in events(sc)] == [2, 5, 9], events(sc)  # 4 is within GAP of 2 and smaller; 1 is under CHANGE
    w = [{"word": " hi", "start": 0, "end": .2}, {"word": " there", "start": .3, "end": .5}]
    assert word_at(w, .35) == "there" and word_at(w, 2) == ""
    print("ok")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["test"]: demo()
    elif a[0] == "frame": frame(a[1], a[2], a[3], [float(x) for x in a[4:8]] or None)
    elif a[0] == "pair": pair(a[1], a[2], a[3], a[4:])
    else: analyze(a[0], a[1])
