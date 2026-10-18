"""Collect every distinct CapCut resource (effect, transition, animation, mask, font, sticker ...) from all projects.

    python3 harvest.py

Read-only on CapCut's side. Writes ~/.claude/capcut/catalog/<kind>.json (full material blocks, ready to clone into a project)
and index.md there (what exists, how often it was used, whether its files are still in CapCut's cache).
A resource is anything with a resource_id/effect_id whose path points into CapCut's download cache.
"""
import collections, glob, json, os

ROOT = os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft")
OUT = os.path.expanduser("~/.claude/capcut/catalog")   # per user: it names your projects, never commit it


def resources(x, kind):
    """Yield (kind, block) for every cached resource inside x, nested ones (fonts, animations) included."""
    if isinstance(x, list):
        for v in x:
            yield from resources(v, kind)
    elif isinstance(x, dict):
        rid = x.get("resource_id") or x.get("effect_id")
        if rid and "/Cache/" in str(x.get("path", "")):
            yield (f"{kind}_{x['type']}" if kind.endswith("animations") else kind), x
        for k, v in x.items():
            if isinstance(v, (dict, list)):
                yield from resources(v, k)               # nested resources are named by their key: fonts, animations


def main():
    found = {}                                           # (kind, id) -> entry
    for f in sorted(glob.glob(f"{ROOT}/*/draft_info.json")):
        project = os.path.basename(os.path.dirname(f))
        try:
            d = json.load(open(f, encoding="utf-8"))
        except (ValueError, UnicodeDecodeError):
            print(f"skipped (not plain JSON): {project}")
            continue
        for kind, mats in d.get("materials", {}).items():
            for k, m in resources(mats, kind):
                rid = str(m.get("resource_id") or m.get("effect_id"))
                cached = all(os.path.exists(p) for p in m["path"].split(";") if p)   # a LUT filter stores "lut;effect"
                # ponytail: keeps the first block seen; parameters (e.g. brightness value) differ per project
                e = found.setdefault((k, rid), {"kind": k, "id": rid, "name": m.get("name") or m.get("type") or "",
                                                "cached": cached, "projects": [], "block": m})
                if cached and not e["cached"]:                   # another project points at a copy that is still on disk
                    e.update(cached=True, block=m)
                if project not in e["projects"]:
                    e["projects"].append(project)

    os.makedirs(OUT, exist_ok=True)
    by_kind = collections.defaultdict(list)
    for e in found.values():
        by_kind[e["kind"]].append(e)
    lines = ["# CapCut catalog", "", f"Harvested from {ROOT}", ""]
    for kind, es in sorted(by_kind.items(), key=lambda kv: -len(kv[1])):
        es.sort(key=lambda e: (-len(e["projects"]), e["name"]))
        json.dump(es, open(f"{OUT}/{kind}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        lines += [f"## {kind} ({len(es)})", "", "| name | projects | cached | id | e.g. in |", "|---|---|---|---|---|"]
        lines += [f"| {e['name']} | {len(e['projects'])} | {'yes' if e['cached'] else 'NO'} | {e['id']} | {e['projects'][0]} |"
                  for e in es]
        lines.append("")
    open(f"{OUT}/index.md", "w", encoding="utf-8").write("\n".join(lines))
    print(f"{len(found)} resources in {len(by_kind)} kinds -> {os.path.abspath(OUT)}")
    for kind, es in sorted(by_kind.items(), key=lambda kv: -len(kv[1])):
        print(f"  {kind:32} {len(es):4}   {sum(not e['cached'] for e in es)} not cached")


if __name__ == "__main__":
    main()
