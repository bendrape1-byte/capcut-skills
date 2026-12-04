"""PNG frames -> MP4 for a CapCut overlay, at an exact frame count. A render still running is padded with its last
frame, no frames at all give a black stand-in, so the clip can go into the project now and later be replaced in place
by the finished file with the same name and frame count (capcut format.md: Adding a video or image overlay).

    python3 encode.py FRAMES_DIR OUT.mp4 COUNT        # FRAMES_DIR/f0000.png ...
"""
import os, subprocess, sys

src, out, count = sys.argv[1], sys.argv[2], int(sys.argv[3])
have = len([f for f in os.listdir(src) if f.startswith("f") and f.endswith(".png")]) if os.path.isdir(src) else 0
x264 = ["-frames:v", str(count), "-c:v", "libx264", "-preset", "slow", "-crf", "12", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
if have:
    pad = f"tpad=stop_mode=clone:stop={count - have}," if count > have else ""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "30", "-i", f"{src}/f%04d.png", "-vf", pad + "format=yuv420p", *x264], check=True)
else:   # ponytail: 9:16 stand-in only; pass a size when a 16:9 scene exists
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=1080x1920:r=30", *x264], check=True)
n = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames",
                    "-of", "csv=p=0", out], capture_output=True, text=True).stdout.strip()
print(f"{have} of {count} frames rendered -> {out}: {n} frames")
