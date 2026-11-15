"""python3 scripts/test_clear.py — checks that only timeline clips count, compound clips included."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent))
from clear import segment_paths

draft = {
    "materials": {
        "videos": [{"id": "a", "path": "/D/on_timeline.mov"}, {"id": "b", "path": "/D/imported_only.mov"}],
        "drafts": [{"id": "c", "draft": {"materials": {"videos": [{"id": "x", "path": "/D/in_compound.mov"}]},
                                         "tracks": [{"segments": [{"material_id": "x"}]}]}}],
    },
    "tracks": [{"segments": [{"material_id": "a"}, {"material_id": "c"}]}],
}
assert segment_paths(draft, set()) == {"/D/on_timeline.mov", "/D/in_compound.mov"}, segment_paths(draft, set())
print("ok")
