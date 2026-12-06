"""Bring a mesh made elsewhere (a downloaded STL, a scan, a sculpt) into the model, and check what carving it did.

    python -m studio.mesh info  FILE                          # is it closed, one body, how big, what units it looks like
    python -m studio.mesh prep  FILE --source URL --license "CC BY 4.0" [--author NAME] [--name skull]
                                [--units in|cm|m | --scale 25.4] [--fit 120] [--center] [--floor] [--keep-bodies]
    python -m studio.mesh skin  PART --mesh skull [--min-wall 1.2] [--samples 20000]

prep repairs the mesh (merges vertices, fixes facing, closes small holes, fuses overlapping bodies into one),
scales it to millimetres, and writes model/mesh/<name>.stl plus a row in model/mesh/SOURCES.md saying where it
came from and under what licence. The model then uses it with  import("mesh/<name>.stl", convexity = 10);

skin is for a part made by hollowing or cutting an imported mesh. It compares the exported part with the
prepared mesh and reports (1) every place where the original outer surface is gone - an opening you meant, or
a cavity that broke through - and (2) where the wall behind the surface is thinner than --min-wall.
The part must use the mesh where it lies (no translate / scale round the import), or pass --offset X Y Z.

The licence matters: a model repository that includes someone else's mesh publishes it. Check that the licence
allows that (and remixing), or keep the repository private.
"""
import datetime
import json
import sys

from .check import _libs
from .export import export
from .project import Project, args, subcommands

UNITS = {"mm": 1.0, "cm": 10.0, "m": 1000.0, "in": 25.4}


def _load(trimesh, path):
    t = trimesh.load(path, force="mesh", process=True)
    if not len(t.faces):
        raise SystemExit(f"{path}: no triangles in it")
    return t


def describe(np, t):
    bodies = t.split(only_watertight=False)
    size = [round(float(v), 2) for v in t.extents]
    big = max(size)
    row = {"triangles": int(len(t.faces)), "size": size, "closed": bool(t.is_watertight), "bodies": int(len(bodies)),
           "facing_consistent": bool(t.is_winding_consistent),
           "volume_cm3": round(float(abs(t.volume)) / 1000, 2) if t.is_watertight else None,
           "min": [round(float(v), 2) for v in t.bounds[0]], "max": [round(float(v), 2) for v in t.bounds[1]]}
    if big < 2:
        row["units_guess"] = "probably metres (the whole thing is under 2 units): --units m"
    elif big < 15:
        row["units_guess"] = "small if these are mm: may be inches (--units in) or cm (--units cm)"
    return row


def _print(name, d, log):
    log(f"  {name}: {d['triangles']} triangles, {d['size'][0]:g} x {d['size'][1]:g} x {d['size'][2]:g}, "
        f"{'closed' if d['closed'] else 'OPEN (has holes)'}, {d['bodies']} {'body' if d['bodies'] == 1 else 'bodies'}"
        + ("" if d["facing_consistent"] else ", faces point inconsistent ways")
        + (f", {d['volume_cm3']} cm^3" if d["volume_cm3"] is not None else ""))
    log(f"  from {d['min']} to {d['max']}")
    if d.get("units_guess"):
        log(f"  units: {d['units_guess']}")


def info(path, log=print):
    np, trimesh, _ = _libs()
    d = describe(np, _load(trimesh, path))
    _print(str(path), d, log)
    return d


def prep(pr, path, name=None, scale=None, units="mm", fit=None, center=False, floor=False, keep_bodies=False,
         source=None, license=None, author=None, log=print):
    np, trimesh, manifold3d = _libs()
    from pathlib import Path
    path = Path(path)
    name = name or "".join(c if c.isalnum() else "_" for c in path.stem.lower()).strip("_")
    t = _load(trimesh, path)
    before = describe(np, t)
    _print("as given", before, log)
    did = []
    t.merge_vertices()
    t.update_faces(t.nondegenerate_faces())
    t.update_faces(t.unique_faces())
    t.remove_unreferenced_vertices()
    if not t.is_winding_consistent or t.volume < 0:
        trimesh.repair.fix_normals(t)
        did.append("fixed facing")
    if not t.is_watertight:
        trimesh.repair.fill_holes(t)
        did.append("closed holes" if t.is_watertight else "tried to close holes")
    bodies = t.split(only_watertight=False)
    if len(bodies) > 1 and not keep_bodies:
        solid = [b for b in bodies if b.is_watertight]
        if len(solid) == len(bodies):                           # overlapping shells become one skin
            total = None
            for b in solid:
                if b.volume < 0:
                    b.invert()
                mf = manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(b.vertices, np.float32),
                                                         tri_verts=np.asarray(b.faces, np.uint32)))
                total = mf if total is None else total + mf
            out = total.to_mesh()
            t = trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=False)
            left = len(t.split(only_watertight=False))
            did.append(f"fused {len(bodies)} bodies into {left}")
        else:
            did.append(f"left {len(bodies)} bodies as they are (some are open, so they can't be fused)")
    factor = scale if scale else UNITS[units]
    if fit:
        factor = fit / float(max(t.extents))
    if factor != 1:
        t.apply_scale(factor)
        did.append(f"scaled x {factor:g}")
    if center:
        c = (t.bounds[0] + t.bounds[1]) / 2
        t.apply_translation([-c[0], -c[1], 0])
        did.append("centred on X and Y")
    if floor:
        t.apply_translation([0, 0, -t.bounds[0][2]])
        did.append("set down on Z = 0")
    after = describe(np, t)
    folder = pr.model / "mesh"
    folder.mkdir(exist_ok=True)
    dst = folder / f"{name}.stl"
    t.export(dst)
    _print(f"model/mesh/{name}.stl", after, log)
    problems = []
    if not after["closed"]:
        problems.append(f"{name}: still not closed. OpenSCAD may refuse to cut it. Repair it in a mesh editor, then prep again")
    if after["bodies"] > 1 and not keep_bodies:
        problems.append(f"{name}: still {after['bodies']} separate bodies")
    if not source or not license:
        problems.append(f"{name}: no --source / --license given. Where a mesh came from and what its licence allows "
                        "must be on record before the model is shared: add them and prep again")
    notes = folder / "SOURCES.md"
    head = ("# Meshes from elsewhere\n\nEvery file in this folder, where it came from, and the licence it is used under. "
            "Written by `python -m studio.mesh prep`.\n\n| File | From | Author | Licence | What was done | Date |\n|---|---|---|---|---|---|\n")
    rows = [r for r in (notes.read_text(encoding="utf-8").splitlines() if notes.exists() else [])
            if r.startswith("| `") and not r.startswith(f"| `{name}.stl`")]
    rows.append(f"| `{name}.stl` | {source or 'NOT RECORDED'} | {author or '-'} | {license or 'NOT RECORDED'} | "
                f"from `{path.name}`: {', '.join(did) or 'nothing changed'} | {datetime.date.today().isoformat()} |")
    notes.write_text(head + "\n".join(sorted(rows)) + "\n", encoding="utf-8", newline="\n")
    log(f"  done: {', '.join(did) or 'nothing needed'}")
    log(f'  use it in the model:  import("mesh/{name}.stl", convexity = 10);')
    log(f"  recorded in model/mesh/SOURCES.md")
    return after, problems


def _rays(np, tris, origins, dirs, chunk=64):
    """Distance from each origin along its direction to the nearest triangle (inf when none)."""
    v0, e1, e2 = tris[:, 0], tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    out = np.full(len(origins), np.inf)
    for i in range(0, len(origins), chunk):
        o, d = origins[i:i + chunk, None, :], dirs[i:i + chunk, None, :]
        h = np.cross(d, e2[None])
        a = (e1[None] * h).sum(-1)
        ok = np.abs(a) > 1e-9
        f = np.where(ok, 1.0 / np.where(ok, a, 1), 0)
        s = o - v0[None]
        u = f * (s * h).sum(-1)
        q = np.cross(s, e1[None])
        v = f * (q * d).sum(-1)
        t = f * (e2[None] * q).sum(-1)
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-4)
        out[i:i + chunk] = np.where(hit, t, np.inf).min(axis=1)
    return out


def skin(pr, part, mesh, min_wall=1.2, samples=20000, offset=(0, 0, 0), tol=None, log=print):
    np, trimesh, _ = _libs()
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    src = pr.model / "mesh" / f"{mesh}.stl"
    if not src.exists():
        raise SystemExit(f"no model/mesh/{mesh}.stl: run  python -m studio.mesh prep  first")
    made = pr.view / f"{part}.stl"
    if not made.exists():
        raise SystemExit(f"no exported part {part!r}")
    orig, cut = _load(trimesh, src), _load(trimesh, made)
    orig.apply_translation(offset)
    pts, face = trimesh.sample.sample_surface_even(orig, samples, seed=1)
    normals = orig.face_normals[face]
    spacing = float(np.sqrt(orig.area / max(len(pts), 1)))
    dense, _ = trimesh.sample.sample_surface(cut, min(400000, max(60000, int(cut.area / (spacing * 0.35) ** 2))), seed=1)
    tol = tol or max(0.3, spacing * 0.6)
    d, _ = cKDTree(dense).query(pts)
    gone = d > tol
    report = {"part": part, "mesh": mesh, "samples": int(len(pts)), "spacing_mm": round(spacing, 2),
              "surface_kept_percent": round(100 * float((~gone).mean()), 1), "openings": [], "thin": []}
    log(f"  {part} against mesh/{mesh}.stl: {report['surface_kept_percent']} % of the original surface is still there "
        f"({len(pts)} sample points, {spacing:.2f} mm apart)")
    if gone.any():
        g = pts[gone]
        pairs = cKDTree(g).query_pairs(spacing * 2.2, output_type="ndarray")
        graph = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(g), len(g)))
        n, label = connected_components(graph, directed=False)
        for k in range(n):
            c = g[label == k]
            area = len(c) * spacing ** 2
            if area < 4 * spacing ** 2:                         # a stray point or two is sampling noise
                continue
            report["openings"].append({"centre": [round(float(v), 1) for v in c.mean(0)], "area_mm2": round(area, 1),
                                       "size": [round(float(v), 1) for v in c.max(0) - c.min(0)]})
        report["openings"].sort(key=lambda o: -o["area_mm2"])
        for o in report["openings"]:
            log(f"  surface missing: about {o['area_mm2']:g} mm^2 round {o['centre']} (a patch {o['size'][0]:g} x {o['size'][1]:g} x {o['size'][2]:g})")
    kept = np.flatnonzero(~gone)
    if len(kept) and min_wall > 0:
        pick = kept[np.linspace(0, len(kept) - 1, min(len(kept), 2500)).astype(int)]
        depth = _rays(np, np.asarray(cut.triangles), pts[pick] - normals[pick] * 0.05, -normals[pick])
        thin = depth < min_wall
        report["thinnest_mm"] = round(float(depth.min()), 2)
        report["thin_percent"] = round(100 * float(thin.mean()), 1)
        if thin.any():
            order = np.argsort(depth)[:8]
            report["thin"] = [{"at": [round(float(v), 1) for v in pts[pick][i]], "wall_mm": round(float(depth[i]), 2)} for i in order if thin[i]]
            log(f"  wall under {min_wall:g} mm at {report['thin_percent']} % of the checked points; thinnest {report['thinnest_mm']} mm. Worst:")
            for r in report["thin"]:
                log(f"      {r['wall_mm']} mm at {r['at']}")
        else:
            log(f"  wall behind the surface: at least {report['thinnest_mm']} mm everywhere checked ({len(pick)} points)")
    (pr.out / f"skin-{part}.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report


def main():
    ap = args(__doc__.split("\n")[0])
    sub = subcommands(ap, dest="cmd", required=True)
    i = sub.add_parser("info", help="look at a mesh file")
    i.add_argument("file")
    p = sub.add_parser("prep", help="repair, scale and add a mesh to model/mesh/")
    p.add_argument("file")
    p.add_argument("--name", help="name in model/mesh/ (default: from the file name)")
    p.add_argument("--units", choices=sorted(UNITS), default="mm", help="units the file is in (default mm)")
    p.add_argument("--scale", type=float, help="scale factor, instead of --units")
    p.add_argument("--fit", type=float, metavar="MM", help="scale so its longest side is this long")
    p.add_argument("--center", action="store_true", help="centre it on X and Y")
    p.add_argument("--floor", action="store_true", help="set its lowest point on Z = 0")
    p.add_argument("--keep-bodies", action="store_true", help="don't fuse separate bodies")
    p.add_argument("--source", help="where it came from (a URL, or 'own work')")
    p.add_argument("--license", help="its licence, e.g. 'CC BY 4.0', 'own work'")
    p.add_argument("--author")
    s = sub.add_parser("skin", help="what is left of the original surface in a carved part, and how thin the wall is")
    s.add_argument("part")
    s.add_argument("--mesh", required=True, help="name of the prepared mesh in model/mesh/")
    s.add_argument("--min-wall", type=float, default=1.2)
    s.add_argument("--samples", type=int, default=20000)
    s.add_argument("--offset", nargs=3, type=float, default=[0, 0, 0], metavar=("X", "Y", "Z"), help="where the model moves the mesh to")
    s.add_argument("--allow-openings", type=int, default=None, metavar="N", help="this many openings are meant: more fails")
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        if a.cmd == "info":
            info(a.file)
            return 0
        if a.cmd == "prep":
            _, problems = prep(pr, a.file, a.name, a.scale, a.units, a.fit, a.center, a.floor, a.keep_bodies, a.source, a.license, a.author)
        else:
            export(pr, log=lambda s: None)
            r = skin(pr, a.part, a.mesh, a.min_wall, a.samples, a.offset)
            problems = [f"wall thinner than {a.min_wall:g} mm in places (thinnest {r['thinnest_mm']} mm)"] if r["thin"] else []
            if a.allow_openings is not None and len(r["openings"]) > a.allow_openings:
                problems.append(f"{len(r['openings'])} places where the surface is missing, {a.allow_openings} expected: one of them is a breakthrough")
            elif a.allow_openings is None and r["openings"]:
                print(f"  {len(r['openings'])} opening(s): check each is one you meant (then pass --allow-openings {len(r['openings'])})")
    except Exception as e:
        print(f"MESH FAILED TO RUN\n{e}", file=sys.stderr)
        return 2
    for p in problems:
        print(f"PROBLEM: {p}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
