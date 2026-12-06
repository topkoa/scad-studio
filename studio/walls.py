"""Wall thickness: find the places where a printed part is thinner than it can be printed.

    python -m studio.walls [part ...] [--min 0.8] [--no-picture]

A wall here is plastic between two faces that look away from each other (within `--angle` degrees of
parallel). The surface of each printed object is covered with sample points; at each one the tool looks
straight in and measures to the far side. Corners, chamfers and the slopes of countersinks are not walls
and are left out, and so are thin specks smaller than `--min-area` (the fins between engraved letters). Parts printed fused into another (`print_with`) are measured together with it, as the
one object they print as. A part marked `"flexure": true` (a living hinge's strip) is not measured.

The limit is `"min_wall"` in the manifest (default 0.8 mm: two lines from a 0.4 mm nozzle), or `"min_wall"`
on a part; a part with `"min_wall": 0` is not measured (a conductive trace, a deliberately thin membrane).
Each thin place is reported with where it is and how thin, and drawn in red in out/walls/.

What it cannot know: which way up the part prints (0.4 mm is two good layers lying flat, and no wall at all
standing up), or how strong a wall has to be. It finds the unprintable, not the too-weak.
"""
import json
import sys

from .check import _libs, load, where  # noqa: F401  (where: same report style as the collision check)
from .export import export
from .project import Project, args

DEFAULT_MIN = 0.8
MAX_POINTS = 300000


def ray_hits(np, tris, origins, dirs, chunk=None):
    """(distance, triangle index) of the nearest triangle along each ray; (inf, -1) when there is none."""
    v0, e1, e2 = tris[:, 0], tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    dist, index = np.full(len(origins), np.inf), np.full(len(origins), -1)
    chunk = chunk or max(1, min(256, 2_000_000 // max(len(tris), 1)))
    for i in range(0, len(origins), chunk):
        o, d = origins[i:i + chunk, None, :], dirs[i:i + chunk, None, :]
        h = np.cross(d, e2[None])
        a = (e1[None] * h).sum(-1)
        ok = np.abs(a) > 1e-12
        f = np.where(ok, 1.0 / np.where(ok, a, 1), 0)
        s = o - v0[None]
        u = f * (s * h).sum(-1)
        q = np.cross(s, e1[None])
        v = f * (q * d).sum(-1)
        t = f * (e2[None] * q).sum(-1)
        t = np.where(ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (t > 1e-4), t, np.inf)
        j = t.argmin(axis=1)
        best = t[np.arange(len(j)), j]
        dist[i:i + chunk] = best
        index[i:i + chunk] = np.where(np.isfinite(best), j, -1)
    return dist, index


def near_hits(np, tris, origins, dirs, reach):
    """ray_hits, but only as far as `reach`: the rays are sorted into cells and each cell is tested against the
    triangles near it, so a part that is thin all over costs seconds, not minutes."""
    dist, index = np.full(len(origins), np.inf), np.full(len(origins), -1)
    lo, hi = tris.min(axis=1), tris.max(axis=1)
    cell = max(5.0, 4 * reach)
    pad = reach + 0.01
    keys = np.floor(origins / cell).astype(np.int64)
    uniq, inverse = np.unique(keys, axis=0, return_inverse=True)
    inverse = inverse.reshape(-1)
    for k, key in enumerate(uniq):
        rays = np.flatnonzero(inverse == k)
        c0, c1 = key * cell - pad, (key + 1) * cell + pad
        close = np.flatnonzero((hi >= c0).all(axis=1) & (lo <= c1).all(axis=1))
        if not len(close):
            continue
        d, j = ray_hits(np, tris[close], origins[rays], dirs[rays])
        ok = (j >= 0) & (d <= reach)
        dist[rays[ok]] = d[ok]
        index[rays[ok]] = close[j[ok]]
    return dist, index


def groups(m):
    """[(host name, [names printed as one object])] for every printed object."""
    parts = {p["name"]: p for p in m["parts"]}
    printed = [n for n, p in parts.items() if p.get("kind") != "bought" and p.get("print") is not False]
    out = []
    for n in printed:
        if "print_with" in parts[n] or parts[n].get("flexure"):      # a flexure is thin on purpose
            continue
        out.append((n, [n] + [c for c in printed if parts[c].get("print_with") == n and not parts[c].get("flexure")]))
    return out


def limit_for(m, name):
    part = next(p for p in m["parts"] if p["name"] == name)
    v = part.get("min_wall", m.get("min_wall", DEFAULT_MIN))
    return float(v)


def measure(np, trimesh, mesh, min_wall, angle=25.0, min_area=1.0, seed=1):
    """Thin places of one closed mesh: [{"at", "size_mm", "thinnest_mm", "area_mm2", "points"}], the spacing used,
    and how many specks smaller than min_area were left out."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    area = float(mesh.area)
    if area <= 0 or len(mesh.faces) == 0:
        return [], 0.0, 0
    spacing = max(min_wall / 2.5, (area / MAX_POINTS) ** 0.5)
    count = int(min(MAX_POINTS * 1.5, max(2000, 1.5 * area / spacing ** 2)))
    pts, face = trimesh.sample.sample_surface(mesh, count, seed=seed)
    pts, normals = np.asarray(pts), np.asarray(mesh.face_normals)[face]
    cos = float(np.cos(np.radians(angle)))

    # First pass, on the points alone: is there surface close behind this point, facing the other way?
    reach = float(np.hypot(min_wall, spacing))
    pairs = cKDTree(pts).query_pairs(reach, output_type="ndarray")
    suspect = np.zeros(len(pts), bool)
    if len(pairs):
        i, j = np.concatenate([pairs[:, 0], pairs[:, 1]]), np.concatenate([pairs[:, 1], pairs[:, 0]])
        d = pts[j] - pts[i]
        depth = -(d * normals[i]).sum(1)
        side = np.linalg.norm(d + depth[:, None] * normals[i], axis=1)
        hit = ((normals[i] * normals[j]).sum(1) < -cos) & (depth > 1e-3) & (depth < min_wall + spacing * 0.5) & (side < spacing)
        suspect[i[hit]] = True
    idx = np.flatnonzero(suspect)
    if not len(idx):
        return [], spacing, 0

    # Second pass, exact: a ray straight in from each suspect point to the far side.
    dist, tri = near_hits(np, np.asarray(mesh.triangles), pts[idx] - normals[idx] * 1e-3, -normals[idx], min_wall)
    far = np.asarray(mesh.face_normals)[np.where(tri >= 0, tri, 0)]
    thin = (tri >= 0) & (dist < min_wall - max(0.02, 0.05 * min_wall)) & ((far * -normals[idx]).sum(1) > cos)
    if not thin.any():
        return [], spacing, 0
    p, t = pts[idx][thin], dist[thin] + 1e-3
    pairs = cKDTree(p).query_pairs(spacing * 3, output_type="ndarray")
    graph = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(p), len(p)))
    n, label = connected_components(graph, directed=False)
    out, specks = [], 0
    for k in range(n):
        sel = label == k
        if sel.sum() * area / len(pts) / 2 < min_area:       # the fins between engraved letters and the like
            specks += 1
            continue
        c = p[sel]
        worst = c[t[sel].argmin()]
        out.append({"at": [round(float(v), 1) for v in worst], "size_mm": [round(float(v), 1) for v in c.max(0) - c.min(0)],
                    "thinnest_mm": round(float(t[sel].min()), 2), "typical_mm": round(float(np.median(t[sel])), 2), "area_mm2": round(float(sel.sum()) * area / len(pts) / 2, 1),
                    "points": c})
    out.sort(key=lambda r: (r["thinnest_mm"], -r["area_mm2"]))
    return out, spacing, specks


def picture(pr, np, trimesh, m, host, members, places, log=print):
    """out/walls/<part>.png: the object see-through, the thin places in red."""
    from .scene import shoot
    try:
        folder = pr.out / "walls"
        folder.mkdir(parents=True, exist_ok=True)
        pts = np.concatenate([r["points"] for r in places])
        if len(pts) > 600:
            pts = pts[np.linspace(0, len(pts) - 1, 600).astype(int)]
        size = max(0.5, float(np.ptp(pts, axis=0).max()) / 60)
        dots = [trimesh.creation.box(extents=[size] * 3, transform=trimesh.transformations.translation_matrix(q)) for q in pts]
        red = folder / f"{host}-thin.stl"
        trimesh.util.concatenate(dots).export(red)
        color = {p["name"]: p.get("color", "#b8bcc4") for p in m["parts"]}
        items = [{"stl": red, "color": "#ff2020"}] + [{"stl": pr.view / f"{n}.stl", "color": color[n], "alpha": 0.4} for n in members]
        spread = float(np.ptp(pts, axis=0).max())
        middle = (pts.max(axis=0) + pts.min(axis=0)) / 2
        return shoot(pr, items, folder / f"{host}.png", look_at=[float(v) for v in middle], distance=max(60, 3 * spread))
    except Exception as e:                                  # the picture is a help, never the reason a check fails
        log(f"  note: no picture of the thin places in {host} ({str(e).splitlines()[0]})")
        return None


def walls(pr, only=None, min_wall=None, angle=25.0, min_area=1.0, pictures=True, log=print, loaded=None):
    """(report rows, problems). Reads the meshes in out/view."""
    np, trimesh, manifold3d = _libs()
    m = pr.resolved()
    meshes, solids = loaded or load(pr, m)
    rows, problems = [], []
    stale = pr.out / "walls"
    if stale.exists() and not only:
        for f in stale.glob("*"):
            f.unlink()
    for host, members in groups(m):
        if only and not set(only) & set(members):
            continue
        limit = float(min_wall) if min_wall is not None else limit_for(m, host)
        if limit <= 0:
            rows.append({"part": host, "skipped": "min_wall is 0"})
            log(f"  {host}: not measured (min_wall 0)")
            continue
        if len(members) == 1:
            mesh = meshes[host]
        else:                                               # the fused object: one solid
            solid = solids[host]
            for c in members[1:]:
                solid = solid + solids[c]
            g = solid.to_mesh()
            mesh = trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts), process=False)
        if not mesh.is_watertight:
            rows.append({"part": host, "skipped": "mesh is not closed"})
            log(f"  {host}: not measured (the mesh is not closed)")
            continue
        places, spacing, specks = measure(np, trimesh, mesh, limit, angle, min_area)
        small = f" ({specks} speck(s) under {min_area:g} mm^2 left out: lettering and the like)" if specks else ""
        name = host if len(members) == 1 else f"{host} (with {', '.join(members[1:])})"
        row = {"part": host, "with": members[1:], "min_wall": limit, "sample_spacing_mm": round(spacing, 2), "specks_ignored": specks,
               "thin": [{k: v for k, v in r.items() if k != "points"} for r in places]}
        if places:
            png = picture(pr, np, trimesh, m, host, members, places, log) if pictures else None
            if png:
                row["picture"] = png.relative_to(pr.root).as_posix()
            worst = places[0]
            more = f", and {len(places) - 1} more place(s)" if len(places) > 1 else ""
            problems.append(f"{name}: wall {worst['typical_mm']:g} mm thick (under {limit:g}; {worst['thinnest_mm']:g} at its thinnest) around {worst['at']}, "
                            f"a patch {worst['size_mm'][0]:g} x {worst['size_mm'][1]:g} x {worst['size_mm'][2]:g} mm{more}"
                            + (f" (picture: {row['picture']})" if png else ""))
            log(f"  {name}: {len(places)} thin place(s), thinnest {worst['thinnest_mm']:g} mm{small}")
            for r in places[:8]:
                log(f"      {r['thinnest_mm']:g} mm at its thinnest around {r['at']} (mostly {r['typical_mm']:g} mm), about {r['area_mm2']:g} mm^2")
        else:
            log(f"  {name}: no wall under {limit:g} mm{small}")
        rows.append(row)
    return rows, problems


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("parts", nargs="*", help="parts to measure (default: every printed part)")
    ap.add_argument("--min", type=float, dest="min_wall", help=f"thinnest wall allowed, mm (default: the manifest's min_wall, or {DEFAULT_MIN})")
    ap.add_argument("--angle", type=float, default=25.0, help="how far from parallel two faces may be and still count as a wall (default 25)")
    ap.add_argument("--min-area", type=float, default=1.0, help="smallest thin patch worth reporting, mm^2 (default 1: "
                    "leaves out the fins between engraved letters)")
    ap.add_argument("--no-picture", action="store_true")
    ap.add_argument("--no-export", action="store_true", help="measure out/view as it is")
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        if not a.no_export:
            export(pr, log=lambda s: None)
        known = {p["name"] for p in pr.resolved()["parts"]}
        unknown = [p for p in a.parts if p not in known]
        if unknown:
            raise ValueError(f"no part named {', '.join(unknown)}")
        rows, problems = walls(pr, a.parts, a.min_wall, a.angle, a.min_area, not a.no_picture)
    except Exception as e:
        print(f"WALLS FAILED TO RUN\n{e}", file=sys.stderr)
        return 2
    (pr.out / "walls.json").write_text(json.dumps({"parts": rows, "problems": problems}, indent=1), encoding="utf-8")
    for p in problems:
        print(f"PROBLEM: {p}")
    print("no thin walls" if not problems else f"{len(problems)} part(s) with thin walls")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
