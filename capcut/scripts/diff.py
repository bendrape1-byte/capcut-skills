"""Show what changed between two CapCut projects, to learn how one CapCut feature is stored.

    python3 diff.py "Before project" "After project"

Lists of objects are matched by their "id", so a moved or inserted item does not show up as everything changing.
"""
import json, os, sys

ROOT = os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft")
NOISE = {"update_time", "create_time", "request_id", "combination_id", "extra_material_refs"}   # change on save/copy


def short(v):
    s = json.dumps(v, ensure_ascii=False)
    return s if len(s) <= 300 else s[:300] + " ..."


def diff(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k in NOISE:
                continue
            if k not in a:
                print(f"+ {path}.{k} = {short(b[k])}")
            elif k not in b:
                print(f"- {path}.{k} (was {short(a[k])})")
            else:
                diff(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, list) and isinstance(b, list):
        if all(isinstance(x, dict) and "id" in x for x in a + b) and (a or b):
            ia, ib = {x["id"]: x for x in a}, {x["id"]: x for x in b}
            # copying a project gives some helper objects new ids; drop removed/added pairs that only differ by id
            body = lambda x: json.dumps({k: v for k, v in x.items() if k != "id"}, sort_keys=True)
            for i in list(ia.keys() - ib.keys()):
                twin = next((j for j in ib.keys() - ia.keys() if body(ib[j]) == body(ia[i])), None)
                if twin:
                    del ia[i], ib[twin]
            for i in ia.keys() - ib.keys():
                print(f"- {path}[id={i}] (was {short(ia[i])})")
            for i in ib.keys() - ia.keys():
                print(f"+ {path}[id={i}] = {short(ib[i])}")
            for i in ia.keys() & ib.keys():
                diff(ia[i], ib[i], f"{path}[id={i}]")
        elif len(a) != len(b):
            print(f"~ {path}: {short(a)}  ->  {short(b)}")
        else:
            for n, (x, y) in enumerate(zip(a, b)):
                diff(x, y, f"{path}[{n}]")
    elif a != b:
        print(f"~ {path}: {short(a)}  ->  {short(b)}")


if __name__ == "__main__":
    load = lambda name: json.load(open(f"{ROOT}/{name}/draft_info.json", encoding="utf-8"))
    diff(load(sys.argv[1]), load(sys.argv[2]))
