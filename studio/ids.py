"""Where to put a small engraved ID on each printed part, out of sight, so loose parts can be told apart.

    python -m studio.ids                 # a suggestion per part: id, face, position, letter size, why
    python -m studio.ids --all           # every candidate spot, not only the best three
    python -m studio.ids --depth 0.4     # engraving depth the wall behind must allow for (default 0.4)

Nothing is changed: the ID is a CAD feature, cut with art_id() from model/art.scad in the part's module, e.g.

    art_id([12, 0, 0], "bottom", "B", size = 4);       // inside the part's difference()

and recorded as "id": "B" on the part in the manifest (the parts sheet then shows it).

How a spot is chosen: flat faces square to an axis, with room for the letters and enough wall behind them, ranked
  1. hidden against another part when assembled (a mating face)
  2. the underside of the whole model
  3. inside the model (something is in the way in every direction it can be seen from)
  4. visible from outside (last resort: say so)
Positions are model coordinates at rest. Also written to out/ids.json.
"""
import json
import string
import sys

from .export import export
from .project import Project, args

FACES = {(0, 0, 1): "top", (0, 0, -1): "bottom", (0, -1, 0): "front", (0, 1, 0): "back", (1, 0, 0): "right", (-1, 0, 0): "left"}
RANK = ["hidden against {by}", "underside of the model", "inside the model", "visible from outside"]


def _ray(np, tris, origin, direction):
    """Distance along the ray to the nearest triangle, or None (Moller-Trumbore over every triangle at once)."""
    v0, e1, e2 = tris[:, 0], tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    h = np.cross(direction, e2)
    a = np.einsum("ij,ij->i", e1, h)
    ok = np.abs(a) > 1e-9
    f = np.where(ok, 1.0 / np.where(ok, a, 1), 0)
    s = origin - v0
    u = f * np.einsum("ij,ij->i", s, h)
    q = np.cross(s, e1)
    v = f * (q @ direction)
    t = f * np.einsum("ij,ij->i", e2, q)
    hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-6)
    return (float(t[hit].min()), int(np.flatnonzero(hit)[t[hit].argmin()])) if hit.any() else None


def _seg_dist(np, p, a, b):
    """Distance from each point p (n,3) to each segment a-b (k,3): (n,k)."""
    ab = b - a
    t = np.clip(np.einsum("nkj,kj->nk", p[:, None, :] - a[None], ab) / np.maximum(np.einsum("kj,kj->k", ab, ab), 1e-12), 0, 1)
    return np.linalg.norm(p[:, None, :] - (a[None] + t[..., None] * ab[None]), axis=2)


def text_size(chars, room):
    """Largest letter height (4 or 3 mm: an ID is meant to be small) whose text fits in a circle of radius `room`, or None."""
    for size in (4, 3):
        if ((0.75 * size * chars) ** 2 + size ** 2) ** 0.5 / 2 + 0.8 <= room:
            return size
    return None


def suggest(pr, depth=0.4):
    try:
        import numpy as np
        import trimesh
    except ImportError as e:
        raise SystemExit(f"studio.ids needs numpy and trimesh ({e.name} is missing): pip install -r requirements.txt")
    m = pr.resolved()
    meshes = {p["name"]: trimesh.load_mesh(pr.view / f"{p['name']}.stl", process=True) for p in m["parts"]}
    owner = np.concatenate([np.full(len(t.faces), i) for i, t in enumerate(meshes.values())])
    everything = np.concatenate([t.triangles for t in meshes.values()])
    names = list(meshes)
    by_name = {p["name"]: p for p in m["parts"]}
    floor = min(t.bounds[0][2] for t in meshes.values())
    report_file = pr.out / "print" / "report.json"
    ups = {n: r.get("up_in_model") for n, r in json.loads(report_file.read_text(encoding="utf-8"))["parts"].items()} if report_file.exists() else {}
    taken = {p["id"] for p in m["parts"] if p.get("id")}
    spare = (c for c in list(string.ascii_uppercase) + [a + b for a in string.ascii_uppercase for b in string.ascii_uppercase] if c not in taken)
    rng = np.random.default_rng(0)
    out = []
    for p in m["parts"]:
        n = p["name"]
        if p.get("kind") == "bought" or p.get("print") is False or "print_with" in p:
            continue
        t = meshes[n]
        pid = p.get("id") or next(spare)
        spots = []
        for fi, faces in enumerate(t.facets):
            normal = t.facets_normal[fi]
            key = tuple(int(round(v)) for v in normal)
            if key not in FACES or abs(np.abs(normal).max() - 1) > 1e-3 or t.facets_area[fi] < 20:
                continue
            tris = t.triangles[faces]
            w = t.area_faces[faces]
            pick = rng.choice(len(faces), size=600, p=w / w.sum())
            bary = rng.dirichlet([1, 1, 1], size=600)
            pts = np.concatenate([np.einsum("ni,nij->nj", bary, tris[pick]), tris.mean(axis=1)])
            edges = t.vertices[t.facets_boundary[fi]]
            room = _seg_dist(np, pts, edges[:, 0], edges[:, 1]).min(axis=1)
            best = int(room.argmax())
            size = text_size(len(pid), float(room[best]))
            if size is None:
                continue
            at = pts[best]
            behind = _ray(np, t.triangles, at - normal * 0.02, -normal)             # wall left behind the engraving
            if behind is None or behind[0] < depth + 0.8:
                continue
            # what covers it: straight out, and four directions tilted 45 degrees
            side = np.eye(3)[[i for i in range(3) if key[i] == 0]]
            looks = [normal] + [(normal + s * k) / 2 ** 0.5 for s in side for k in (1, -1)]
            hits = [_ray(np, everything, at + normal * 0.02, d) for d in looks]
            straight = hits[0]
            by = names[owner[straight[1]]] if straight else None
            if straight and straight[0] <= 1.0 and by_name[by].get("print_with") == n:
                continue                                                         # the floor of this part's own inlay pocket
            if straight and straight[0] <= 1.0 and by != n:
                rank = 0
            elif key == (0, 0, -1) and at[2] <= floor + 0.5:
                rank = 1
            elif all(hits):
                rank = 2
            else:
                rank = 3
            spots.append({"rank": rank, "why": RANK[rank].format(by=by), "face": FACES[key], "at": [round(float(v), 1) for v in at],
                          "size": size, "room_mm": round(float(room[best]), 1), "wall_behind_mm": round(behind[0], 1),
                          "on_bed": bool(ups.get(n)) and tuple(-int(round(v)) for v in ups[n]) == key})
        spots.sort(key=lambda s: (s["rank"], not s["on_bed"], -s["room_mm"]))
        out.append({"part": n, "label": p.get("label") or n, "id": pid, "has_id": bool(p.get("id")), "spots": spots})
    return out


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("--all", action="store_true", help="list every candidate spot")
    ap.add_argument("--depth", type=float, default=0.4, help="engraving depth in mm (default 0.4)")
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        export(pr, log=lambda s: None)
        rows = suggest(pr, a.depth)
    except Exception as e:
        print(f"IDS FAILED\n{e}", file=sys.stderr)
        return 2
    (pr.out / "ids.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    for r in rows:
        print(f"{r['part']}: id {r['id']}" + (" (already in the manifest)" if r["has_id"] else " (suggested)"))
        if not r["spots"]:
            print("    no flat face with room for it and enough wall behind: use a tag, or a smaller mark placed by hand")
        for s in r["spots"] if a.all else r["spots"][:3]:
            print(f"    art_id({s['at']}, \"{s['face']}\", \"{r['id']}\", size = {s['size']});   // {s['why']}"
                  + (", prints on the bed" if s["on_bed"] else "") + f"; {s['room_mm']} mm of room, {s['wall_behind_mm']} mm of wall behind")
    return 0


if __name__ == "__main__":
    sys.exit(main())
