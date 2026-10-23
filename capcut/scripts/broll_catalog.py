"""Catalog a client's own B-roll scene by scene, so edits can pick it by description.

    ~/.claude/capcut/.venv/bin/python broll_catalog.py scan <client> [folder ...] [--no-speech]
    ~/.claude/capcut/.venv/bin/python broll_catalog.py todo <client> [n]
    ~/.claude/capcut/.venv/bin/python broll_catalog.py note <client> notes.json

scan: finds the videos in the folders (and in every folder scanned before), splits each at its cuts into scenes,
saves one contact sheet per scene, transcribes speech (mlx-whisper) and reads which CapCut projects already use which
part. A file already in the catalog is not read again. A file that is gone stays in, marked missing, so the notes
survive an unmounted drive. A file keeps its notes when it moves: a clip is its file name plus size.
todo: the clips still without a description, with the contact sheets to look at.
note: merges descriptions, context and things to avoid (format: capcut SKILL.md, "Client B-roll") and rewrites broll.md.

Writes ~/.claude/skills/capcut-<client>/broll/: broll.json (all data), broll.md (to read and grep), frames/.
It names the client's files: it lives in the private preset, never in this repo.
"""
import glob, hashlib, json, os, re, shutil, subprocess, sys, tempfile, unicodedata

SKILLS = os.path.expanduser("~/.claude/skills")
PROJECTS = os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft")
EXTS = (".mov", ".mp4", ".m4v", ".mts", ".mkv", ".avi")
CUT = 0.3         # ffmpeg scene score that counts as a cut
MIN_SCENE = 0.5   # s; a shorter scene (a flash, a whip pan) joins the one before
WHISPER = "mlx-community/whisper-large-v3-turbo"


def nfc(s):
    return unicodedata.normalize("NFC", s)   # macOS may store umlauts decomposed


def tilde(p):
    home = os.path.expanduser("~")
    return "~" + p[len(home):] if p.startswith(home + "/") else p


def lib_dir(client):
    preset = f"{SKILLS}/capcut-{client}"
    if not os.path.isfile(f"{preset}/SKILL.md"):
        sys.exit(f"No preset {tilde(preset)}. Make it first with /capcut-new.")
    return f"{preset}/broll"


def load(out):
    f = f"{out}/broll.json"
    return json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {"roots": [], "folders": {}, "clips": {}}


def save(out, client, cat):
    os.makedirs(out, exist_ok=True)
    tmp = f"{out}/broll.json.tmp"
    json.dump(cat, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, f"{out}/broll.json")   # a crash mid-write must not eat the notes
    open(f"{out}/broll.md", "w", encoding="utf-8").write(markdown(client, cat))


def clip_id(path):
    """Same file name and size = same clip, so notes follow a file into another folder"""
    key = f"{nfc(os.path.basename(path))}|{os.path.getsize(path)}"
    return hashlib.sha1(key.encode()).hexdigest()[:8]


def probe(path):
    r = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path],
                                  capture_output=True, text=True, check=True).stdout)
    v = next(s for s in r["streams"] if s["codec_type"] == "video")
    w, h = v["width"], v["height"]
    rot = v.get("tags", {}).get("rotate") or next((d["rotation"] for d in v.get("side_data_list", []) if "rotation" in d), 0)
    if int(float(rot)) % 180:   # phone footage: stored landscape, shown portrait
        w, h = h, w
    num, den = map(int, v.get("avg_frame_rate", "0/1").split("/"))
    return {"duration": round(float(r["format"].get("duration") or v.get("duration") or 0), 2), "width": w, "height": h,
            "fps": round(num / den, 2) if den else 0, "audio": any(s["codec_type"] == "audio" for s in r["streams"]),
            "hdr": v.get("color_transfer") in ("arib-std-b67", "smpte2084")}   # HLG / PQ: stills look flat, the clip does not


def scenes(path, p):
    """[(in, out)] in s from the file start, split where ffmpeg scores a frame as a cut"""
    vf = f"scale=160:-2,select='gt(scene,{CUT})',showinfo"
    for hw in ((["-hwaccel", "videotoolbox"] if sys.platform == "darwin" else []), []):
        r = subprocess.run(["ffmpeg", "-nostats", "-v", "info", *hw, "-i", path, "-an", "-vf", vf, "-f", "null", "-"],
                           capture_output=True, text=True)
        if r.returncode == 0:
            break
    else:
        raise RuntimeError(r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "ffmpeg failed")
    starts, dur = [0.0], p["duration"]
    for t in sorted(float(x) for x in re.findall(r"Parsed_showinfo.*pts_time:\s*([\d.]+)", r.stderr)):
        if t - starts[-1] >= MIN_SCENE and dur - t >= MIN_SCENE:
            starts.append(round(t, 2))
    return list(zip(starts, starts[1:] + [dur]))


def frame_times(a, b):
    """One frame for a short scene, else first, last and one about every 4 s between, at most 6"""
    if b - a < 1.5:
        return [round((a + b) / 2, 2)]
    n, a, b = min(6, 2 + int((b - a) // 4)), a + 0.25, b - 0.25
    return [round(a + (b - a) * i / (n - 1), 2) for i in range(n)]


def sheet(path, times, out):
    """The frames side by side, at most three to a row, about 400 px each, in time order"""
    tmp = tempfile.mkdtemp()
    try:
        for i, t in enumerate(times):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1",
                            "-vf", "scale=400:400:force_original_aspect_ratio=decrease", f"{tmp}/{i:02d}.jpg"], check=True)
        n = len(glob.glob(f"{tmp}/*.jpg"))   # a seek past the last frame writes nothing
        if not n:
            raise RuntimeError(f"no frame at {times}")
        cols = 2 if n == 4 else min(n, 3)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{tmp}/%02d.jpg", "-vf",
                        f"tile={cols}x{-(-n // cols)}:padding=6", "-frames:v", "1", out], check=True)
    finally:
        shutil.rmtree(tmp)


def speech(path):
    """[(start s, text)] of what is said, dropping Whisper's inventions over silence and noise"""
    import mlx_whisper
    wav = tempfile.mktemp(suffix=".wav")
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vn", "-ac", "1", "-ar", "16000", wav], check=True)
        r = mlx_whisper.transcribe(wav, path_or_hf_repo=WHISPER, condition_on_previous_text=False)
    finally:
        if os.path.exists(wav):
            os.remove(wav)
    return [[round(s["start"], 2), s["text"].strip()] for s in r["segments"]
            if s["text"].strip() and s.get("no_speech_prob", 0) < 0.5 and s.get("avg_logprob", 0) > -1]


def analyse(path, cid, out, old, talk):
    p = probe(path)
    said = speech(path) if talk and p["audio"] else []
    prev = {sc["in"]: sc for sc in (old or {}).get("scenes", [])}
    os.makedirs(f"{out}/frames/{cid}", exist_ok=True)
    sc = []
    for k, (a, b) in enumerate(scenes(path, p), 1):
        times = frame_times(a, b)
        sheet(path, times, f"{out}/frames/{cid}/s{k}.jpg")
        o = next((v for t, v in prev.items() if abs(t - a) < 0.2), {})   # keep notes on a scene found again
        sc.append({"in": a, "out": b, "frames": times, "sheet": f"frames/{cid}/s{k}.jpg",
                   "said": " ".join(t for s, t in said if a <= s < b), "desc": o.get("desc", ""), "avoid": o.get("avoid", "")})
    c = {"path": path, **{k: p[k] for k in ("duration", "width", "height", "fps", "audio", "hdr")}, "missing": False,
         "context": "", "avoid": "", "used": [], "scenes": sc}
    c.update({k: old[k] for k in ("context", "avoid") if old and old.get(k)})
    return c


def usage(paths):
    """{path: [[project, in s, out s]]}: which part of which library file each CapCut project shows"""
    used = {}
    if not os.path.isdir(PROJECTS):
        return used
    for name in sorted(os.listdir(PROJECTS)):   # dot folders (.recycle_bin) are deleted projects: not a use
        f = f"{PROJECTS}/{name}/draft_info.json"
        if name.startswith(".") or not os.path.isfile(f):
            continue
        try:
            d = json.load(open(f, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        vids = {m["id"]: nfc(m.get("path", "")) for m in d.get("materials", {}).get("videos", [])}
        for t in d.get("tracks", []):
            for s in t.get("segments", []):
                path, st = vids.get(s.get("material_id")), s.get("source_timerange") or {}
                if path in paths and st:
                    a = st["start"] / 1e6
                    used.setdefault(path, []).append([name, round(a, 2), round(a + st["duration"] / 1e6, 2)])
    return used


def scan(client, folders, talk=True):
    out = lib_dir(client)
    cat = load(out)
    cat["roots"] += [r for r in (os.path.abspath(os.path.expanduser(f)) for f in folders) if r not in cat["roots"]]
    for root in cat["roots"]:
        if not os.path.isdir(root):
            print(f"not found, skipped (drive not mounted?): {tilde(root)}")
            continue
        files = sorted(nfc(os.path.join(d, n)) for d, _, ns in os.walk(root) for n in ns
                       if n.lower().endswith(EXTS) and not n.startswith("."))
        for i, f in enumerate(files, 1):
            cid = clip_id(f)
            c = cat["clips"].get(cid)
            if c and c["path"] != f and os.path.exists(c["path"]):
                print(f"[{i}/{len(files)}] same file as {tilde(c['path'])}, skipped: {tilde(f)}")
                continue
            if c and all(os.path.isfile(f"{out}/{s['sheet']}") for s in c["scenes"]):
                c["path"] = f   # known clip, maybe moved
                continue
            try:
                cat["clips"][cid] = analyse(f, cid, out, c, talk)
                print(f"[{i}/{len(files)}] {os.path.relpath(f, root)}: {len(cat['clips'][cid]['scenes'])} scenes", flush=True)
            except ImportError:
                sys.exit("mlx-whisper missing: run with ~/.claude/capcut/.venv/bin/python, or add --no-speech")
            except Exception as e:   # one broken file must not stop the folder
                print(f"[{i}/{len(files)}] skipped {os.path.relpath(f, root)}: {e}", flush=True)
        save(out, client, cat)   # after each folder, so a crash later keeps what is done
    used = usage({c["path"] for c in cat["clips"].values()})
    for c in cat["clips"].values():
        c["missing"], c["used"] = not os.path.exists(c["path"]), used.get(c["path"], [])
    save(out, client, cat)
    todo_n = sum(1 for c in cat["clips"].values() if not c["missing"] and any(not s["desc"] for s in c["scenes"]))
    print(f"{len(cat['clips'])} clips -> {tilde(out)}/broll.md ({todo_n} still to describe: todo)")


def todo(client, n=10):
    out = lib_dir(client)
    cat = load(out)
    left = [(k, c) for k, c in sorted(cat["clips"].items(), key=lambda kc: kc[1]["path"])
            if not c["missing"] and any(not s["desc"] for s in c["scenes"])]
    print(f"{len(left)} clips still to describe" + (f", next {min(n, len(left))}:" if left else "."))
    for cid, c in left[:n]:
        hdr = "  HDR: the frames look flat and pale, the clip does not" if c.get("hdr") else ""
        print(f"\n{cid}  {tilde(c['path'])}  {c['duration']} s {c['width']}x{c['height']}{hdr}")
        for k, s in enumerate(c["scenes"], 1):
            if not s["desc"]:
                said = f'  said: "{s["said"]}"' if s["said"] else ""
                print(f"  scene {k}  {s['in']}-{s['out']} s  {out}/{s['sheet']}  (frames at {s['frames']}){said}")


def note(client, notes_file):
    out = lib_dir(client)
    cat, notes = load(out), json.load(open(notes_file, encoding="utf-8"))
    for folder, v in notes.get("folders", {}).items():
        f = os.path.abspath(os.path.expanduser(folder))
        cat["folders"].setdefault(f, {"context": "", "avoid": ""}).update({k: v[k] for k in ("context", "avoid") if k in v})
    for cid, v in notes.get("clips", {}).items():
        c = cat["clips"].get(cid) or sys.exit(f"No clip {cid} in the catalog, nothing saved.")
        c.update({k: v[k] for k in ("context", "avoid") if k in v})
        for k, s in v.get("scenes", {}).items():
            if not 1 <= int(k) <= len(c["scenes"]):
                sys.exit(f"Clip {cid} has scenes 1-{len(c['scenes'])}, not {k}. Nothing saved.")
            s = {"desc": s} if isinstance(s, str) else s
            c["scenes"][int(k) - 1].update({f: s[f] for f in ("desc", "avoid") if f in s})
    save(out, client, cat)
    print(f"saved -> {tilde(out)}/broll.md")


def cell(s):
    return s.replace("|", "/").replace("\n", " ")


def markdown(client, cat):
    L = [f"# B-roll: {client}", "",
         "One row per scene: `clip/scene`, in and out in seconds of the source file (source_timerange; stay inside one",
         "scene, its out is a cut), what you see, what is said. Never use a clip, scene or folder with an Avoid line, or",
         "a clip marked MISSING. Used: CapCut projects that already show that part of the file. Contact sheets in",
         "frames/, all data in broll.json; change notes with `broll_catalog.py note`, not by hand.", ""]
    by_dir = {}
    for cid, c in cat["clips"].items():
        by_dir.setdefault(os.path.dirname(c["path"]), []).append((cid, c))
    for d in sorted(by_dir):
        L += [f"## {tilde(d)}", ""]
        for f, v in sorted(cat["folders"].items()):
            if d == f or d.startswith(f + "/"):
                L += [f"{k.capitalize()} ({tilde(f)}): {v[k]}" for k in ("context", "avoid") if v.get(k)]
        L += [""] if L[-1] else []
        for cid, c in sorted(by_dir[d], key=lambda kc: kc[1]["path"]):
            w, h = c["width"], c["height"]
            shape = "vertical" if h > w else "horizontal" if w > h else "square"
            sound = f"{'with' if c['audio'] else 'no'} sound{', HDR' if c.get('hdr') else ''}"
            L += [f"### {cid} {os.path.basename(c['path'])}{' MISSING' if c['missing'] else ''}", "",
                  f"{c['duration']} s, {shape} {w}x{h}, {c['fps']} fps, {sound}"]
            L += [f"{k.capitalize()}: {c[k]}" for k in ("context", "avoid") if c.get(k)]
            if c["used"]:
                L.append("Used: " + ", ".join(f"{p} ({a}-{b})" for p, a, b in c["used"]))
            L += ["", "| scene | in | out | what you see | said |", "|---|---|---|---|---|"]
            for k, s in enumerate(c["scenes"], 1):
                desc = cell(s["desc"]) or "_not described_"
                if s.get("avoid"):
                    desc += f" **Avoid: {cell(s['avoid'])}**"
                L.append(f"| {cid}/{k} | {s['in']} | {s['out']} | {desc} | {cell(s['said'])} |")
            L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) < 2 or args[0] not in ("scan", "todo", "note") or (args[0] == "note" and len(args) < 3):
        sys.exit(__doc__)
    cmd, client, rest = args[0], args[1], args[2:]
    if cmd == "scan":
        scan(client, rest, "--no-speech" not in sys.argv)
    elif cmd == "todo":
        todo(client, int(rest[0]) if rest else 10)
    else:
        note(client, rest[0])
