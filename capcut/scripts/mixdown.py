"""All the sound of a saved project, rendered from its draft_info.json the way CapCut plays it: stems voice / sfx /
music plus the full mix, then each sound effect's loudness against the voice around it. A preview (render_preview.py
--mix) lets you hear the mix, but a sound effect as loud as the voice is easy to miss by ear on laptop speakers.

    python mixdown.py "Project name" OUTDIR       # OUTDIR/voice.wav sfx.wav music.wav mix.wav

Voice: the clips' own sound (not muted, not separated; format.md: Separated sound), audio pieces from a file that is
also on a video track (its separated or extracted sound) and voice-over recordings; music: other audio pieces of 15 s
or more; sound effects: the rest. Prints which file went where. Each piece at its volume and speed; not rendered:
volume keyframes, fades, audio effects. Overlapping effects are measured together.
"""
import json, os, re, subprocess, sys

ROOT = os.environ.get("CAPCUT_ROOT") or os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft")   # CAPCUT_ROOT: a stage (capcut.py)
MUSIC_MIN = 15e6   # µs


def render(pieces, total, out):
    # CapCut stores a compound clip's sound (Resources/combination/*_audio.m4a) obfuscated: ffmpeg cannot open it
    bad = {p for p, _ in pieces if subprocess.run(["ffprobe", "-v", "error", p], capture_output=True).returncode}
    for p in sorted(bad):
        print(f"skipped, not readable (CapCut-encoded?): {p}", file=sys.stderr)
    pieces = [(p, s) for p, s in pieces if p not in bad]
    files = sorted({p for p, _ in pieces})
    fc = ";".join(f"[{files.index(p)}:a]atrim={src['start'] / 1e6}:{(src['start'] + src['duration']) / 1e6},asetpts=PTS-STARTPTS,"
                  f"{'atempo=%s,' % s['speed'] if s.get('speed', 1) != 1 else ''}volume={s.get('volume', 1)},"
                  f"aformat=sample_rates=48000:channel_layouts=stereo,adelay={round(s['target_timerange']['start'] * 0.048)}S:all=1[a{i}]"
                  for i, (p, s) in enumerate(pieces) for src in [s["source_timerange"]])
    fc += ";" + "".join(f"[a{i}]" for i in range(len(pieces))) + f"amix=inputs={len(pieces)}:normalize=0,apad=whole_dur={total / 1e6}[o]"
    subprocess.run(["ffmpeg", "-y", "-v", "error", *sum((["-i", f] for f in files), []), "-filter_complex", fc,
                    "-map", "[o]", "-ar", "48000", "-c:a", "pcm_f32le", out], check=True)   # float: volumes above 1 do not clip


def loudness(f):
    """Integrated LUFS, and the momentary loudness (400 ms window) every 100 ms as [(t, LUFS)]."""
    r = subprocess.run(["ffmpeg", "-nostats", "-i", f, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s*(-?[\d.]+) LUFS", r)[-1]), \
        [(float(t), float(m)) for t, m in re.findall(r"t:\s*([\d.]+)\s+TARGET.*?M:\s*(-?[\d.]+)", r)]


def stems(d, folder):
    """{"voice": [(file, segment), ...], "sfx": [...], "music": [...]}: every piece CapCut plays, by role."""
    mats = {m["id"]: m for v in d["materials"].values() if isinstance(v, list) for m in v if isinstance(m, dict) and "id" in m}
    path = lambda m: re.sub(r"##_draftpath_placeholder_[^#]+_##", folder, m.get("path", ""))
    out = {"voice": [], "sfx": [], "music": []}
    on_video = {path(mats.get(s["material_id"], {})) for t in d["tracks"] if t["type"] == "video" for s in t["segments"]}
    for t in d["tracks"]:
        for s in t["segments"]:
            m = mats.get(s["material_id"], {})
            if t["type"] not in ("video", "audio") or s.get("volume", 1) <= 0:
                continue
            if not os.path.exists(path(m)):
                if t["type"] == "audio" or m.get("has_audio"):
                    print("missing, not rendered:", path(m) or s["material_id"])
                continue
            if t["type"] == "video":
                # silent in CapCut: sound separated, or bit 1 of extra_type_option (format.md, Separated sound)
                if m.get("has_audio") and not m.get("has_sound_separated") and not m.get("extra_type_option", 0) & 1:
                    out["voice"].append((path(m), s))
            elif m.get("type") == "record" or path(m) in on_video:   # not the type: whooshes from a video file are video_original_sound too
                out["voice"].append((path(m), s))
            else:
                out["music" if s["target_timerange"]["duration"] >= MUSIC_MIN else "sfx"].append((path(m), s))
    return out


def main(name, outdir):
    folder = f"{ROOT}/{name}"
    d = json.load(open(f"{folder}/draft_info.json", encoding="utf-8"))
    st = stems(d, folder)
    os.makedirs(outdir, exist_ok=True)
    level = {}
    for k, pieces in st.items():
        print(f"{k:6s}{len(pieces):4d} pieces:", ", ".join(sorted({os.path.basename(p) for p, _ in pieces}))[:300])
        if pieces:
            render(pieces, d["duration"], f"{outdir}/{k}.wav")
            level[k] = loudness(f"{outdir}/{k}.wav")
    render([x for v in st.values() for x in v], d["duration"], f"{outdir}/mix.wav")
    print("integrated LUFS:", "  ".join(f"{k} {v[0]}" for k, v in level.items()), f"  mix {loudness(f'{outdir}/mix.wav')[0]}")
    if "sfx" not in level or "voice" not in level:
        return
    peak = lambda m, a, b: max([x for t, x in m if a <= t <= b] or [-70.0])
    print("each sound effect: its momentary peak against the voice's peak within 1.5 s around it (dB, minus = under the voice)")
    for p, s in sorted(st["sfx"], key=lambda x: x[1]["target_timerange"]["start"]):
        a = s["target_timerange"]["start"] / 1e6
        b = a + s["target_timerange"]["duration"] / 1e6
        fx, vo = peak(level["sfx"][1], a, b + 0.4), peak(level["voice"][1], a - 1.5, b + 1.5)
        print(f"  {a:7.2f}s  {os.path.basename(p)[:40]:40s} vol {s.get('volume', 1):.3f}  peak {fx:6.1f}  voice {vo:6.1f}  {fx - vo:+5.1f}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
