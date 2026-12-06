"""Let other people design add-ons for the model without having its source: hand out a kit, check what comes back.

    python -m studio.addon kit                    # out/addon/<name>-addon-kit.zip
    python -m studio.addon check their_part.stl   # does a submitted mesh fit?

In the manifest:

  "addon": {"reference": ["base"],                 # parts an add-on attaches to: their meshes go in the kit
            "keep_out": ["lid", "pin"],            # parts an add-on must stay clear of, through all their motion
            "clear": 0.3,                          # optional: gap an add-on must leave to both, mm (default 0: it may touch)
            "envelope": [[-60, -40, 0], [60, 40, 80]],     # optional box the add-on must stay inside
            "points": [{"name": "left rail", "at": "$rail_left", "dir": [0, 0, 1], "fastener": "M3 heat-set insert"}]}

The kit holds reference.stl (what to build against), keep_out.stl (the space moving parts sweep, as one mesh),
kit.json (the attachment points, envelope, clearance, bed size) and a README with the rules. Only the listed
parts go in: nothing else of the model is given away.

check loads a mesh in the model's coordinates (the same as reference.stl) and reports: closed, one body, fits
the bed, inside the envelope, clear of the reference and of the keep-out, and which attachment points it
reaches (within `--reach` mm, default 1). Exit 1 when it does not fit.
"""
import json
import sys
import zipfile

from .check import _libs, load, poses, save_solid, where, world_matrices
from .export import export
from .project import Project, args, subcommands


def _spec(m):
    a = m.get("addon")
    if not a or not a.get("reference"):
        raise SystemExit('no "addon" section with "reference" parts in the manifest (see python -m studio.addon -h)')
    names = [p["name"] for p in m["parts"]]
    bad = [n for n in a["reference"] + a.get("keep_out", []) if n not in names]
    if bad:
        raise SystemExit(f"addon: unknown part(s) {', '.join(bad)}")
    return a


def _solids(pr, m, a):
    """(reference solid, keep-out solid or None): the reference at rest, the keep-out swept through every pose."""
    np, trimesh, manifold3d = _libs()
    _, solids = load(pr, m)
    all_poses, _ = poses(m, pr.root)
    rest = world_matrices(np, m, all_poses[0][1])
    ref = None
    for n in a["reference"]:
        s = solids[n].transform(rest[n][:3, :])
        ref = s if ref is None else ref + s
    keep, seen = None, set()
    for _, joints in all_poses:
        mats = world_matrices(np, m, joints)
        for n in a.get("keep_out", []):
            key = (n, np.round(mats[n], 6).tobytes())
            if key in seen:
                continue
            seen.add(key)
            s = solids[n].transform(mats[n][:3, :])
            keep = s if keep is None else keep + s
    return ref, keep


def kit(pr, log=print):
    np, trimesh, _ = _libs()
    m = pr.resolved()
    a = _spec(m)
    ref, keep = _solids(pr, m, a)
    out = pr.out / "addon"
    out.mkdir(parents=True, exist_ok=True)
    name = m.get("name", "model")
    files = [save_solid(np, trimesh, ref, out / "reference.stl")]
    if keep is not None:
        files.append(save_solid(np, trimesh, keep, out / "keep_out.stl"))
    info = {"model": name, "units": "mm", "front": "-Y", "up": "+Z", "bed": m.get("bed"), "clear_mm": a.get("clear", 0),
            "envelope": a.get("envelope"), "points": a.get("points", []), "reference_parts": a["reference"],
            "keep_out_parts": a.get("keep_out", [])}
    (out / "kit.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    R = [f"# Add-on kit: {name}", "", "Everything needed to design a part that fits this model. Units are millimetres; front faces -Y, up is +Z.", "",
         "- `reference.stl`: what your part attaches to. Design in these coordinates and do not move it: your part is checked where it lies.",
         "- `keep_out.stl`: space other parts move through. Stay out of it." if keep is not None else "",
         "- `kit.json`: the numbers below, for scripts.", "", "## Rules", "",
         (f"- Leave at least {info['clear_mm']:g} mm between your part and the reference" if info["clear_mm"] else
          "- Your part may touch the reference but must not run into it") + (", and the same for the keep-out." if keep is not None else "."),
         f"- Stay inside the box from {a['envelope'][0]} to {a['envelope'][1]}." if a.get("envelope") else "",
         f"- It must print on a {m['bed'][0]:g} x {m['bed'][1]:g} x {m['bed'][2]:g} mm bed, as one closed body." if m.get("bed") else "- One closed body.",
         "- Send an STL in the reference's coordinates.", ""]
    if info["points"]:
        R += ["## Attachment points", "", "| Name | At (x, y, z) | Facing | Fastener | Notes |", "|---|---|---|---|---|"]
        R += [f"| {p.get('name', '')} | {p.get('at')} | {p.get('dir', '')} | {p.get('fastener', '')} | {p.get('note', '')} |" for p in info["points"]]
        R.append("")
    (out / "README.md").write_text("\n".join(x for x in R if x is not None), encoding="utf-8", newline="\n")
    dst = out / f"{name}-addon-kit.zip"
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files + [out / "kit.json", out / "README.md"]:
            z.write(f, f.name)
    log(f"  {dst.relative_to(pr.root).as_posix()}: reference ({', '.join(a['reference'])})"
        + (f", keep-out ({', '.join(a['keep_out'])})" if keep is not None else "") + f", {len(info['points'])} attachment point(s)")
    return dst


def check_mesh(pr, path, reach=1.0, log=print):
    np, trimesh, manifold3d = _libs()
    m = pr.resolved()
    a = _spec(m)
    ref, keep = _solids(pr, m, a)
    t = trimesh.load(path, force="mesh", process=True)
    problems, clear = [], a.get("clear", 0)
    bodies = len(t.split(only_watertight=False))
    size = [round(float(v), 1) for v in t.extents]
    log(f"  {path}: {len(t.faces)} triangles, {size[0]:g} x {size[1]:g} x {size[2]:g} mm, {'closed' if t.is_watertight else 'OPEN'}, {bodies} body(ies)")
    if not t.is_watertight:
        problems.append("the mesh is not closed")
    if bodies != 1:
        problems.append(f"{bodies} separate bodies")
    bed = m.get("bed")
    if bed and not all(x <= y for x, y in zip(sorted(size), sorted(bed))):
        problems.append(f"{size} mm does not fit the bed {bed}")
    env = a.get("envelope")
    if env:
        lo, hi = t.bounds
        out = [f"{ax} {lo[i]:.1f} to {hi[i]:.1f} (allowed {env[0][i]:g} to {env[1][i]:g})" for i, ax in enumerate("xyz")
               if lo[i] < env[0][i] - 1e-6 or hi[i] > env[1][i] + 1e-6]
        if out:
            problems.append("outside the envelope: " + ", ".join(out))
    if t.is_watertight:
        solid = manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(t.vertices, np.float32), tri_verts=np.asarray(t.faces, np.uint32)))
        fat = solid
        if clear > 0:                                         # the add-on grown by the clearance: touching this is too close
            fat = manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(t.vertices + t.vertex_normals * clear, np.float32),
                                                      tri_verts=np.asarray(t.faces, np.uint32)))
            if fat.is_empty() or fat.volume() < solid.volume():
                fat = solid
        for label, other in (("the reference", ref), ("the keep-out space", keep)):
            if other is None:
                continue
            hard = solid ^ other
            if hard.volume() > 0.5:
                problems.append(f"runs into {label}: {hard.volume():.1f} mm^3 around {where(hard)[0]}")
            elif fat is not solid and (fat ^ other).volume() > 0.5:
                near = fat ^ other
                problems.append(f"closer than {clear:g} mm to {label} around {where(near)[0]}")
    reached = []
    pts = a.get("points", [])
    if pts:
        from scipy.spatial import cKDTree
        cloud, _ = trimesh.sample.sample_surface(t, 60000, seed=1)
        d, _ = cKDTree(cloud).query(np.array([p["at"] for p in pts], float))
        for p, dist in zip(pts, d):
            ok = dist <= reach + 0.3                          # 0.3: the sampling's own coarseness
            reached.append({"name": p.get("name", ""), "distance_mm": round(float(dist), 1), "reached": bool(ok)})
            log(f"  attachment point {p.get('name', '')!r}: " + ("reached" if ok else f"not reached (nearest surface {dist:.1f} mm away)"))
        if not any(r["reached"] for r in reached):
            problems.append("reaches none of the attachment points: it has nothing to hold on to")
    (pr.out / "addon").mkdir(parents=True, exist_ok=True)
    (pr.out / "addon" / "check.json").write_text(json.dumps({"file": str(path), "size_mm": size, "points": reached, "problems": problems}, indent=1), encoding="utf-8")
    return problems


def main():
    ap = args(__doc__.split("\n")[0])
    sub = subcommands(ap, dest="cmd", required=True)
    sub.add_parser("kit", help="make the kit to hand out")
    c = sub.add_parser("check", help="check a mesh someone sent")
    c.add_argument("file")
    c.add_argument("--reach", type=float, default=1.0, help="how close to an attachment point counts as reaching it, mm")
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        export(pr, log=lambda s: None)
        if a.cmd == "kit":
            kit(pr)
            return 0
        problems = check_mesh(pr, a.file, a.reach)
    except Exception as e:
        print(f"ADDON FAILED TO RUN\n{e}", file=sys.stderr)
        return 2
    for p in problems:
        print(f"PROBLEM: {p}")
    print("it fits" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
