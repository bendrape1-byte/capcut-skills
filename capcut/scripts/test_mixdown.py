"""stems(): which clips CapCut plays. Run: python3 test_mixdown.py"""
import os, tempfile
import mixdown

f = tempfile.NamedTemporaryFile(suffix=".mp4").name
open(f, "w").close()
clip = lambda i, **m: ({"id": i, "path": f, "has_audio": True, **m}, {"material_id": i, "target_timerange": {"start": 0, "duration": 1}})
cases = [clip("plays"), clip("separated", has_sound_separated=True), clip("bit1", extra_type_option=1),
         clip("bit1+flag", has_sound_separated=True, extra_type_option=1), clip("bit2", extra_type_option=2)]
d = {"materials": {"videos": [m for m, _ in cases]}, "tracks": [{"type": "video", "segments": [s for _, s in cases]}]}
got = [s["material_id"] for _, s in mixdown.stems(d, "")["voice"]]
assert got == ["plays", "bit2"], got          # bit 1 silences a clip even with the flag off; bit 2 does not
os.remove(f)
print("ok")
