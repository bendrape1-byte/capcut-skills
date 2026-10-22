"""Local video file -> job folder with transcript.json + transcript.txt.

Run with the capcut venv: ~/.claude/capcut/.venv/bin/python transcribe.py FILE [--prompt "Name One, Name Two"]
--prompt spells names and special terms right. The skill never downloads videos.
"""
import argparse, json, os, re, sys
from pathlib import Path

os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")  # keep the output short enough to read
JOBS = Path.home() / "Movies" / "Clipper"
MODEL = "mlx-community/whisper-large-v3-turbo"


def stamp(sec):
    return "%02d:%02d:%02d" % (sec // 3600, sec % 3600 // 60, sec % 60)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("--prompt")
    a = ap.parse_args()
    if re.match(r"https?://", a.source):
        sys.exit("This skill does not download videos. Ask the user to download the video and give you the file.")
    src = Path(a.source).expanduser().resolve()
    if not src.is_file():
        sys.exit("source not found: %s" % src)

    import mlx_whisper
    r = mlx_whisper.transcribe(str(src), path_or_hf_repo=MODEL, word_timestamps=True, verbose=None, initial_prompt=a.prompt)
    segments = [{"start": float(s["start"]), "end": float(s["end"]), "text": s["text"].strip()} for s in r["segments"]]
    words = [{"word": w["word"].strip(), "start": float(w["start"]), "end": float(w["end"])}
             for s in r["segments"] for w in s.get("words", [])]
    if not segments:
        sys.exit("transcript is empty")

    job = JOBS / src.stem
    job.mkdir(parents=True, exist_ok=True)
    (job / "job.json").write_text(json.dumps({"source": str(src)}, indent=2))
    (job / "transcript.json").write_text(json.dumps({"segments": segments, "words": words}, ensure_ascii=False))
    (job / "transcript.txt").write_text(
        "\n".join("[%s] %s" % (stamp(s["start"]), s["text"]) for s in segments), encoding="utf-8")
    print(json.dumps({"job": str(job), "segments": len(segments), "words": len(words), "duration": stamp(segments[-1]["end"])}))


if __name__ == "__main__":
    main()
