"""What changed in the model since the last time this was run: per part, the material added and removed.

    python -m studio.changes [--note "what and why"]    # compare with the model as it was at the last run
    python -m studio.changes --again                    # compare with the same starting point as the last run
    python -m studio.changes --reset                    # forget: the model as it is now becomes the starting point

Prints, per part, how much material was added and removed and where (boxes in model coordinates), and writes
the pieces to out/view/changes/ so the viewer can draw them: added in green, removed in red, with the model as
it was before one click away. A part that is not listed did not change: read the list to see that a change
touched only what it was meant to.

Each run moves the starting point forward to the model as it is now, so the next run shows the next change.
After a further fix to the same change, --again keeps the starting point, so the user still sees the whole
change. The first starting point is taken by the first export of a project.
"""
import json
import shutil
import sys
import time

from .export import export
from .project import Project, args

MIN_MM3 = 0.01            # a piece smaller than this is rounding, not a change
MAX_PLACES = 12


def _folder(pr):
    return pr.out / "changes"


def snapshot(pr, dst):
    """Copy the exported model (meshes and resolved manifest) to dst."""
    m = pr.resolved()
    tmp = dst.with_name(dst.name + ".new")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    for p in m["parts"]:
        shutil.copyfile(pr.view / f"{p['name']}.stl", tmp / f"{p['name']}.stl")
    (tmp / "manifest.json").write_text(json.dumps({**m, "taken": time.strftime("%Y-%m-%d %H:%M:%S")}), encoding="utf-8")
    shutil.rmtree(dst, ignore_errors=True)
    tmp.replace(dst)


def ensure_base(pr):
    """The first export of a project is the first starting point."""
    if not (_folder(pr) / "base" / "manifest.json").exists():
        snapshot(pr, _folder(pr) / "base")


def _version(part):
    return str(part.get("mesh", "")).rpartition("?v=")[2]


def _solid(np, trimesh, manifold3d, path):
    t = trimesh.load_mesh(path, process=True)
    s = manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(t.vertices, np.float32), tri_verts=np.asarray(t.faces, np.uint32)))
    return None if s.is_empty() and len(t.faces) else s


def _places(solid, what):
    out = []
    for piece in solid.decompose():
        v = piece.volume()
        if v < MIN_MM3:
            continue
        b = [round(float(x), 2) for x in piece.bounding_box()]
        out.append({"what": what, "mm3": round(v, 2), "min": b[:3], "max": b[3:], "at": [round((b[i] + b[i + 3]) / 2, 2) for i in range(3)]})
    return sorted(out, key=lambda p: -p["mm3"])


def _manifest_notes(old, new):
    """Changes the meshes do not show: joints and how parts hang together."""
    notes = []
    oj, nj = old.get("joints", {}), new.get("joints", {})
    for j in sorted(set(oj) | set(nj)):
        if j not in oj:
            notes.append(f"joint {j}: new")
        elif j not in nj:
            notes.append(f"joint {j}: removed")
        elif oj[j] != nj[j]:
            keys = [k for k in sorted(set(oj[j]) | set(nj[j])) if oj[j].get(k) != nj[j].get(k)]
            notes.append(f"joint {j}: " + ", ".join(f"{k} {oj[j].get(k)!r} -> {nj[j].get(k)!r}" for k in keys))
    op = {p["name"]: p for p in old["parts"]}
    for p in new["parts"]:
        q = op.get(p["name"])
        if q:
            for k in ("parent", "joint", "explode"):
                if p.get(k) != q.get(k):
                    notes.append(f"{p['name']}: {k} changed")
    return notes


def compare(pr, base, log=print):
    """The changes from the snapshot in `base` to the exported model, written to out/view/changes/."""
    from .check import _libs, save_solid
    np, trimesh, manifold3d = _libs()
    old, new = json.loads((base / "manifest.json").read_text(encoding="utf-8")), pr.resolved()
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dst = pr.view / "changes.new"
    shutil.rmtree(dst, ignore_errors=True)
    dst.mkdir(parents=True)
    url = lambda name: f"/view/changes/{name}?v={stamp}"
    old_parts, new_parts = {p["name"]: p for p in old["parts"]}, {p["name"]: p for p in new["parts"]}
    rows, detail_only = [], []
    for name, p in new_parts.items():
        row = {"name": name, "label": p.get("label", name), "color": p.get("color", "#b8bcc4")}
        if name not in old_parts:
            s = _solid(np, trimesh, manifold3d, pr.view / f"{name}.stl")
            rows.append({**row, "kind": "new", "added_mm3": round(s.volume(), 1) if s else None, "removed_mm3": 0, "places": []})
            continue
        if _version(old_parts[name]) == _version(p):
            continue
        shutil.copyfile(base / f"{name}.stl", dst / f"{name}.before.stl")
        row.update(kind="changed", before=url(f"{name}.before.stl"), places=[])
        a = _solid(np, trimesh, manifold3d, base / f"{name}.stl")
        b = _solid(np, trimesh, manifold3d, pr.view / f"{name}.stl")
        if a is None or b is None:                      # not a closed mesh: there is a before and an after, but no "where"
            rows.append({**row, "added_mm3": None, "removed_mm3": None, "unclear": "not a closed mesh: cannot say where it changed"})
            continue
        added, removed = _places(b - a, "added"), _places(a - b, "removed")
        if not added and not removed:
            detail_only.append(name)
            continue
        for what, places, solid in (("added", added, b - a), ("removed", removed, a - b)):
            row[f"{what}_mm3"] = round(sum(q["mm3"] for q in places), 1)
            if places:
                save_solid(np, trimesh, solid, dst / f"{name}.{what}.stl")
                row[what] = url(f"{name}.{what}.stl")
        row["more_places"] = max(0, len(added) + len(removed) - MAX_PLACES)
        row["places"] = sorted(added + removed, key=lambda q: -q["mm3"])[:MAX_PLACES]
        rows.append(row)
    for name, p in old_parts.items():
        if name not in new_parts:
            shutil.copyfile(base / f"{name}.stl", dst / f"{name}.before.stl")
            rows.append({"name": name, "label": p.get("label", name), "color": p.get("color", "#b8bcc4"), "kind": "gone",
                         "before": url(f"{name}.before.stl"), "added_mm3": 0, "removed_mm3": None, "places": []})
    out = {"id": stamp, "made": time.strftime("%Y-%m-%d %H:%M:%S"), "since": old.get("taken"), "parts": rows,
           "versions": {n: _version(p) for n, p in new_parts.items()}, "also": _manifest_notes(old, new), "detail_only": detail_only}
    if not rows:                                        # nothing to show: what the viewer has stays
        shutil.rmtree(dst, ignore_errors=True)
        return out
    (dst / "changes.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    live = pr.view / "changes"
    shutil.rmtree(live, ignore_errors=True)
    dst.replace(live)
    return out


def describe(out):
    lines = []
    box = lambda q: ", ".join(f"{ax} {q['min'][i]:g}..{q['max'][i]:g}" for i, ax in enumerate("xyz"))
    for r in out["parts"]:
        if r["kind"] == "new":
            lines.append(f"{r['name']}: new part")
        elif r["kind"] == "gone":
            lines.append(f"{r['name']}: removed from the model")
        elif r.get("unclear"):
            lines.append(f"{r['name']}: changed ({r['unclear']})")
        else:
            lines.append(f"{r['name']}: " + ", ".join(f"{sign}{r[k]:g} mm3" for sign, k in (("+", "added_mm3"), ("-", "removed_mm3")) if r[k]))
            for q in r["places"]:
                lines.append(f"    {q['what']:7} {q['mm3']:g} mm3 at {box(q)}")
            if r.get("more_places"):
                lines.append(f"    and {r['more_places']} smaller place(s)")
    lines += [f"manifest: {n}" for n in out["also"]]
    if out["detail_only"]:
        lines.append("re-meshed with no material added or removed: " + ", ".join(out["detail_only"]))
    return lines


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("--again", action="store_true", help="compare with the same starting point as the last run")
    ap.add_argument("--reset", action="store_true", help="make the model as it is now the starting point and show no changes")
    ap.add_argument("--note", default="", help="a line for the user, shown above the list in the viewer: what changed and why")
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        export(pr, log=lambda s: None)
    except Exception as e:
        print(f"EXPORT FAILED\n{e}", file=sys.stderr)
        return 1
    folder = _folder(pr)
    base, shown = folder / "base", folder / "shown"
    if a.reset:
        snapshot(pr, base)
        shutil.rmtree(shown, ignore_errors=True)
        shutil.rmtree(pr.view / "changes", ignore_errors=True)
        print("starting point: the model as it is now")
        return 0
    if not a.again and (shown / "manifest.json").exists():
        shutil.rmtree(base, ignore_errors=True)
        shown.replace(base)
    if not (base / "manifest.json").exists():
        snapshot(pr, base)
        print("nothing to compare with yet: the model as it is now is the starting point")
        return 0
    out = compare(pr, base)
    if a.note and out["parts"]:
        out["note"] = a.note[:600]
        (pr.view / "changes" / "changes.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    snapshot(pr, shown)
    lines = describe(out)
    print(f"since {out['since'] or 'the starting point'}:")
    print("\n".join(lines) if lines else "no part changed" + (": the viewer keeps the list it had" if (pr.view / "changes").exists() else ""))
    if out["parts"]:
        print("shown in the viewer under \"What changed\" (out/view/changes/). Parts not listed are as they were.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
