#!/usr/bin/env python3
"""Sound effects on their own track (/capcut-learn): split a video's sound into speech, music and effects with a
separation model, then list the hits on the effects track. Under speech and music a hit detector on the full mix
mostly finds plosives and drum hits; on the effects track it finds the added sounds.

    python sfx_track.py VIDEO OUTDIR             stems, effects.tsv, sfx/ (below); use analyze.py's OUTDIR
    python sfx_track.py score OUTDIR "Project"   how many of a CapCut project's sound effects OUTDIR found
    python sfx_track.py test                     self-test of the detector (no model, no video)

Run with ~/.claude/capcut/.venv/bin/python (numpy, onnxruntime: install.sh). The model (BandIt v2, multilingual
checkpoint, ~149 MB) is downloaded once into ~/.claude/capcut/models and checked against its SHA-256. CPU only.

OUTDIR gets:
  stems/speech.wav, music.wav, effects.wav   the three tracks, 48 kHz mono
  effects.tsv      hits on the effects track: time (where the sound starts to rise), length, level (dBFS after
                   levelling the video to -14 LUFS, so a quiet video's effects clear the floor too), coarse type
                   (a hint), the level of the track around it, group (the same sound used again gets the same
                   group), the word being spoken and the picture event within 0.15 s (when analyze.py has written
                   words.json / events.tsv in OUTDIR)
  mix_onsets.tsv   the same detector on the full mix, for comparison (what you get without the split)
  sfx/F1.wav ...   one clip per group (its loudest use), for `earshot describe` / `earshot match` against the library

score: the ground truth is the project's sound-effect pieces as mixdown.py sorts them (audio pieces under 15 s that
are not the voice), each at the moment it starts to sound (first 10 ms above its peak - 20 dB), not its clip start.
A sound effect counts as found when a hit is within TOL s of it; a hit counts as right when a sound effect is.

Ported from rea-video (https://github.com/JuneYaooo/rea-video, rea_video/effects.py), Copyright 2026 JuneYaooo,
Apache License 2.0 (LICENSE-rea-video.txt beside this file). Changed: standalone script, model location, picture
events and words beside each hit, clips per group, the mix comparison, the score against a CapCut project, and in
the hit detector: levelling by loudness, the start moved back to where the rise begins, a new attack inside a hit
starts the next one, a shorter merge window.
Model: Watcharasupat, Wu and Orife, "Remastering Divide and Remaster" (arXiv 2407.07275), weights CC BY-SA 4.0, as
the ONNX conversion rea-video uses (weights unchanged).
"""
import csv, hashlib, json, os, subprocess, sys, urllib.request
from pathlib import Path

import numpy as np

MODELS = Path(os.path.expanduser("~/.claude/capcut/models"))
MODEL = "bandit-v2-multi.onnx"
# where rea-video gets it: a third party's GitHub release, not the model's authors; the checksum below is what holds
MODEL_URL = "https://github.com/xuankhanh/MediaDownloader/releases/download/separator-models-v1/bandit-v2-multi.onnx"
MODEL_SHA256 = "319b6293f007e27b43026953ef80d88bb000cf52bbc5ffc382683c97445171e4"
THREADS = 2

SR, N_FFT, HOP = 48000, 2048, 512          # the checkpoint's STFT
CHUNK_S, STEP_S = 8.0, 4.0                 # trained on 8 s chunks; half-overlapped windows, cross-faded
STEMS = ("speech", "music", "effects")     # order of the model's masks
WINDOW = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N_FFT) / N_FFT)).astype(np.float32)

# hits: 10 ms frames, a rise over the recent median, a floor, merged when close (rea-video's values)
FRAME = 480
FLOOR_DB, RISE_DB = -40.0, 12.0
MERGE_S = 0.12                             # rea-video: 0.3; a stacked effect (a ding 0.2 s after a whoosh) is its own hit
REATTACK_DB = 6.0                          # inside a hit, a jump this big in 10 ms starts the next one
QUIET_FLOOR_DB, SILENT_BED_DB = -58.0, -80.0   # over digital silence a quiet sound was still placed on purpose
TARGET_LUFS = -14.0                        # tracks are levelled to this (by the mix's loudness) before the floor applies
SAME_SOUND = 0.85                          # cosine of band-energy shapes: repeats of one effect ~0.95, others <= 0.5
EDGES = np.geomspace(80, 16000, 25)
NEAR_EVENT = 0.15                          # s: a picture event this close is listed beside the hit
TOL = 0.1                                  # s: score tolerance
MUSIC_MIN = 15e6                           # µs, as mixdown.py


# --- model -------------------------------------------------------------------------------------------------------

def model_path():
    p = MODELS / MODEL
    if not p.exists():
        MODELS.mkdir(parents=True, exist_ok=True)
        print(f"downloading {MODEL} (~149 MB) once into {MODELS}", file=sys.stderr)
        tmp = p.with_suffix(".part")
        urllib.request.urlretrieve(MODEL_URL, tmp)
        tmp.rename(p)
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    if h.hexdigest() != MODEL_SHA256:
        p.unlink()
        sys.exit(f"{MODEL}: checksum does not match, deleted; run again to download it again")
    return p


def session():
    import onnxruntime as ort
    so = ort.SessionOptions()
    so.intra_op_num_threads = THREADS
    return ort.InferenceSession(str(model_path()), so, providers=["CPUExecutionProvider"])


# --- audio -------------------------------------------------------------------------------------------------------

def load_mono(path, start=None, dur=None, speed=1.0):
    seek = (["-ss", f"{start:.6f}"] if start else []) + (["-t", f"{dur:.6f}"] if dur else [])
    af = ["-af", f"atempo={speed}"] if speed != 1 else []
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-threads", "1", *seek, "-i", str(path), "-vn", *af,
                        "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    if r.returncode or not r.stdout:
        return None
    return np.frombuffer(r.stdout, np.float32).copy()


def save_wav(y, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-c:a", "pcm_s16le", str(path)], input=np.clip(y, -1, 1).astype(np.float32).tobytes(), check=True)


def _stft(y):
    y = np.pad(y, (N_FFT // 2, N_FFT // 2), mode="reflect")
    n = 1 + (len(y) - N_FFT) // HOP
    idx = np.arange(N_FFT)[:, None] + HOP * np.arange(n)[None, :]
    return np.fft.rfft(y[idx] * WINDOW[:, None], axis=0) / np.sqrt(N_FFT)


def _istft(S, length):
    fr = np.fft.irfft(S * np.sqrt(N_FFT), n=N_FFT, axis=0) * WINDOW[:, None]
    n = fr.shape[1]
    out = np.zeros(N_FFT + HOP * (n - 1))
    wsum = np.zeros_like(out)
    for i in range(n):
        out[i * HOP:i * HOP + N_FFT] += fr[:, i]
        wsum[i * HOP:i * HOP + N_FFT] += WINDOW ** 2
    return (out / np.maximum(wsum, 1e-8))[N_FFT // 2:N_FFT // 2 + length]


def separate(x, sess):
    """Mono 48 kHz signal -> (3, n): speech, music, effects."""
    ch, step = int(CHUNK_S * SR), int(STEP_S * SR)
    fade = np.hanning(ch).astype(np.float32)
    starts = list(range(0, max(1, len(x) - ch + step), step))
    out = np.zeros((3, len(x)), np.float32)
    wts = np.zeros(len(x), np.float32)
    for a in starts:
        seg = x[a:a + ch]
        n = len(seg)
        if n < ch:
            seg = np.pad(seg, (0, ch - n))
        S = _stft(seg)
        m = sess.run(None, {"spec": np.stack([S.real, S.imag], -1)[None].astype(np.float32)})[0][0]   # 3, F, T, 2
        w = fade[:n] if len(starts) > 1 else np.ones(n, np.float32)
        for k in range(3):
            out[k, a:a + n] += _istft((m[k, ..., 0] + 1j * m[k, ..., 1]) * S, ch)[:n] * w
        wts[a:a + n] += w
    return out / np.maximum(wts, 1e-6)


# --- hits --------------------------------------------------------------------------------------------------------

def lufs(path):
    """Integrated loudness of a file's sound, or None."""
    r = subprocess.run(["ffmpeg", "-nostats", "-nostdin", "-threads", "1", "-i", str(path), "-vn", "-af", "ebur128",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    v = [float(x) for x in __import__("re").findall(r"I:\s*(-?[\d.]+) LUFS", r)]
    return v[-1] if v and v[-1] > -70 else None


def frames_db(y):
    n = len(y) // FRAME
    return 20 * np.log10(np.sqrt((y[:n * FRAME].reshape(n, FRAME) ** 2).mean(1)) + 1e-9)


def kind(seg):
    """Coarse type from length, brightness and tonality: click / pop / ding / whoosh / impact / other. A hint only."""
    dur = len(seg) / SR
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) + 1e-9
    freqs = np.fft.rfftfreq(len(seg), 1 / SR)
    centroid = float((spec * freqs).sum() / spec.sum())
    flat = float(np.exp(np.log(spec).mean()) / spec.mean())   # 0 tonal .. 1 noise-like
    if dur < 0.06:
        return "click"
    if flat < 0.08 and dur >= 0.25:
        return "ding"
    if flat < 0.15:
        return "pop"
    if centroid < 700:
        return "impact"
    if dur >= 0.25:
        return "whoosh"
    return "other"


def detect(y):
    """Hits in a mono 48 kHz track: [{t, dur, level_db, type, bed_db}]."""
    db = frames_db(y)
    n = len(db)
    out = []
    i = last = 5
    stacked = False                        # i is a new attack inside the hit before (the median there is that hit)
    while i < n:
        base = float(db[i - 1]) if stacked else float(np.median(db[max(0, i - 30):i]))
        quiet_ok = db[i] > QUIET_FLOOR_DB and float(np.median(db[max(0, i - 150):i])) < SILENT_BED_DB
        if stacked or ((db[i] > FLOOR_DB or quiet_ok) and db[i] - base > RISE_DB):
            split, j, stacked = stacked, i, False   # the end, from the frame that fired
            while j < n - 1 and db[j + 1] > max(db[i] - 20, base + 6) and j - i < 300:
                if j > i + 2 and db[j + 1] - db[j] >= REATTACK_DB and db[j + 1] > FLOOR_DB:
                    stacked = True
                    break
                j += 1
            s = i                          # the start: back to where the rise began, not into the hit before
            while not split and s > max(1, last) and db[s - 1] < db[s] and db[s - 1] > base + 3:
                s -= 1
            last = j + 1
            t, dur = s * FRAME / SR, (j - s + 1) * FRAME / SR
            if out and t - (out[-1]["t"] + out[-1]["dur"]) < MERGE_S and not split:   # a second attack of one sound
                out[-1]["dur"] = round(t + dur - out[-1]["t"], 3)
                out[-1]["level_db"] = max(out[-1]["level_db"], round(float(db[s:j + 1].max()), 1))
            else:
                out.append({"t": round(t, 3), "dur": round(dur, 3), "level_db": round(float(db[s:j + 1].max()), 1)})
            i = j + 1
            continue
        i += 1
    for e in out:
        a = int(e["t"] * SR)
        e["type"] = kind(y[a:a + max(int(e["dur"] * SR), FRAME)])
        i0, i1 = int(e["t"] * SR / FRAME), int((e["t"] + e["dur"]) * SR / FRAME)
        ctx = np.r_[db[max(0, i0 - 150):max(0, i0 - 10)], db[i1 + 10:i1 + 150]]
        e["bed_db"] = round(float(np.median(ctx)), 1) if len(ctx) else -120.0
    return out


def _shape(y, e):
    a = int(e["t"] * SR)
    seg = y[a:a + int(min(max(e["dur"], 0.08), 0.4) * SR)]
    if len(seg) < FRAME:
        return None
    sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) ** 2
    f = np.fft.rfftfreq(len(seg), 1 / SR)
    v = np.log10(np.array([sp[(f >= lo) & (f < hi)].sum() for lo, hi in zip(EDGES[:-1], EDGES[1:])]) + 1e-12)
    v = v - v.mean()
    n = np.linalg.norm(v)
    return v / n if n > 0 else None


def group(hits, y):
    """Sets hit["group"] (F1, F2, ... in order of first use); returns {group: index of its loudest hit}."""
    reps, shapes = {}, [_shape(y, e) for e in hits]
    for i, (e, v) in enumerate(zip(hits, shapes)):
        for g, r in reps.items():
            w, d1, d2 = shapes[r], max(e["dur"], 0.02), max(hits[r]["dur"], 0.02)
            if v is not None and w is not None and float(v @ w) >= SAME_SOUND and max(d1, d2) / min(d1, d2) <= 2.5:
                e["group"] = g
                if e["level_db"] > hits[r]["level_db"]:
                    reps[g] = i
                break
        else:
            e["group"] = f"F{len(reps) + 1}"
            reps[e["group"]] = i
    return reps


# --- context from analyze.py ---------------------------------------------------------------------------------------

def context(out, hits):
    words = json.loads((out / "words.json").read_text()) if (out / "words.json").exists() else []
    events = []
    if (out / "events.tsv").exists():
        events = [(r["n"], float(r["t"])) for r in csv.DictReader(open(out / "events.tsv"), delimiter="\t")]
    for e in hits:
        w = [x for x in words if x["start"] - 0.05 <= e["t"] <= x["end"] + 0.05]
        e["word"] = w[0]["word"].strip() if w else ""
        near = [(abs(t - e["t"]), n, t) for n, t in events if abs(t - e["t"]) <= NEAR_EVENT]
        e["event"] = (lambda d, n, t: f"{n} ({t - e['t']:+.2f}s)")(*min(near)) if near else ""


def write_tsv(path, hits, cols):
    with open(path, "w") as f:
        f.write("n\t" + "\t".join(cols) + "\n")
        for k, e in enumerate(hits):
            f.write(f"{k}\t" + "\t".join(str(e.get(c, "")) for c in cols) + "\n")


def run(video, out):
    out = Path(out)
    x = load_mono(video)
    if x is None or len(x) < SR // 2:
        sys.exit(f"{video}: no sound")
    stems = separate(x, session())
    for name, y in zip(STEMS, stems):
        save_wav(y, out / "stems" / f"{name}.wav")
    loud = lufs(video)
    gain = 10 ** (float(np.clip(TARGET_LUFS - loud, -24, 24)) / 20) if loud is not None else 1.0
    fx = stems[2] * gain                   # levels in effects.tsv are after this gain
    hits = detect(fx)
    reps = group(hits, fx)
    context(out, hits)
    cols = ["t", "dur", "level_db", "type", "bed_db", "group", "word", "event"]
    write_tsv(out / "effects.tsv", hits, cols)
    write_tsv(out / "mix_onsets.tsv", detect(x * gain), ["t", "dur", "level_db", "type", "bed_db"])
    clips = out / "sfx"
    clips.mkdir(exist_ok=True)
    for old in clips.glob("F*.wav"):
        old.unlink()
    for g, i in reps.items():
        e = hits[i]
        a, b = max(0, int((e["t"] - 0.05) * SR)), int((e["t"] + e["dur"] + 0.15) * SR)
        save_wav(fx[a:b], clips / f"{g}.wav")
    lvl = 20 * np.log10(np.sqrt((fx ** 2).mean()) + 1e-9)
    print(f"{len(hits)} hits on the effects track ({len(reps)} different sounds); mix {loud} LUFS, levelled to "
          f"{TARGET_LUFS:g}: effects track {lvl:.1f} dBFS -> {out}")


# --- score against a CapCut project --------------------------------------------------------------------------------

def truth(project):
    """[(onset s on the timeline, file name)] for the project's sound-effect pieces."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "capcut" / "scripts"))
    import mixdown
    folder = f"{mixdown.ROOT}/{project}"
    d = json.load(open(f"{folder}/draft_info.json", encoding="utf-8"))
    out = []
    for p, s in mixdown.stems(d, folder)["sfx"]:
        src, tgt, sp = s["source_timerange"], s["target_timerange"], s.get("speed", 1) or 1
        y = load_mono(p, src["start"] / 1e6, src["duration"] / 1e6, sp)
        t0 = tgt["start"] / 1e6
        if y is not None and len(y) >= FRAME:
            db = frames_db(y)
            t0 += int(np.argmax(db > db.max() - 20)) * FRAME / SR
        out.append((round(t0, 3), os.path.basename(p)))
    return sorted(out)


def match(truth_t, hits_t):
    found = [any(abs(h - t) <= TOL for h in hits_t) for t in truth_t]
    right = [any(abs(h - t) <= TOL for t in truth_t) for h in hits_t]
    return found, right


def score(out, project):
    out = Path(out)
    tr = truth(project)
    print(f"{len(tr)} sound effects in the project, found within {TOL} s:")
    res = {}
    for name in ("effects.tsv", "mix_onsets.tsv"):
        hits = [float(r["t"]) for r in csv.DictReader(open(out / name), delimiter="\t")]
        found, right = match([t for t, _ in tr], hits)
        res[name] = found
        print(f"  {name:15s} {sum(found):3d} of {len(tr)} found   {sum(right):3d} of {len(hits)} hits are one")
    print("missed on the effects track:")
    for (t, f), ok in zip(tr, res["effects.tsv"]):
        if not ok:
            print(f"  {t:7.2f}s  {f}")


# --- self-test ------------------------------------------------------------------------------------------------------

def demo():
    rng = np.random.default_rng(0)
    y = (rng.standard_normal(SR * 4) * 10 ** (-90 / 20)).astype(np.float32)   # near-silent bed
    tt = np.arange(int(0.3 * SR)) / SR
    ding = (0.3 * np.sin(2 * np.pi * 1800 * tt) * np.exp(-tt * 6)).astype(np.float32)
    for t in (0.5, 2.0):
        y[int(t * SR):int(t * SR) + len(ding)] += ding
    click = (rng.standard_normal(int(0.02 * SR)) * 0.3).astype(np.float32)
    y[int(3.2 * SR):int(3.2 * SR) + len(click)] += click
    hits = detect(y)
    assert [round(h["t"], 1) for h in hits] == [0.5, 2.0, 3.2], hits
    assert hits[0]["type"] == "ding" and hits[2]["type"] == "click", hits
    reps = group(hits, y)
    assert hits[0]["group"] == hits[1]["group"] != hits[2]["group"] and len(reps) == 2, hits
    assert match([1.0, 2.0], [1.05, 3.0]) == ([True, False], [True, False])
    sw = (rng.standard_normal(int(0.4 * SR)) * np.linspace(0, 0.3, int(0.4 * SR)) ** 2 * 10).astype(np.float32)
    y2 = (rng.standard_normal(SR * 2) * 10 ** (-90 / 20)).astype(np.float32)
    y2[SR:SR + len(sw)] += sw                                    # a swell from silence: starts at 1.0 s, loud by 1.3 s
    h = detect(y2)
    assert len(h) == 1 and 1.0 <= h[0]["t"] <= 1.1, h
    print("ok")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["test"]:
        demo()
    elif a and a[0] == "score":
        score(a[1], a[2])
    elif len(a) == 2:
        run(a[0], a[1])
    else:
        sys.exit(__doc__)
