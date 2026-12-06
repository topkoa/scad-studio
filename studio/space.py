"""Find room inside the model: where does a box of a given size fit without touching anything, through all
of the model's motion?

    python -m studio.space                                  # how much free room there is, the biggest cube that fits
    python -m studio.space --box 36 20 8 --name battery     # where a 36 x 20 x 8 mm thing can go
    python -m studio.space --box 36 20 8 --near 0 0 10      # ... as close to this point as it can
    python -m studio.space --inside base lid --ignore old_battery --clear 1.5
    python -m studio.space --box 60 20 8 --turn z           # also turned about Z, every 15 degrees (or: --turn z 30)

"Inside" is the convex hull (the shrink-wrapped outline) of the --inside parts, default all of them. Taken away
from it: every part, at every pose the collision check uses (so a moving part's whole sweep is kept clear),
grown by --clear mm. What is left is cut into small cubes (--pitch) and searched with the box in all six
upright orientations, and with --turn in the same six turned about one model axis. Sizes are rounded up to
whole cubes, so a place it reports really is free; a place that would fit with less than one cube to spare
may be missed (two cubes, for a turned box).

For each orientation that fits: the centre, in model coordinates, a line of OpenSCAD to paste, and how much
spare room there is round it. Writes out/space.json and a picture of the best place, out/space.png.
It knows nothing about how the thing gets in there (see "insertion" in studio.check) or its wires.
"""
import itertools
import json
import sys

from .check import _libs, poses, world_matrices
from .export import export
from .project import Project, args
from .voxels import voxelize


def free_space(pr, inside=None, ignore=(), clear=1.0, pitch=None, log=print):
    """(free grid, origin, pitch): True where a point is inside the hull and at least `clear` from every part."""
    np, trimesh, _ = _libs()
    try:
        from scipy import ndimage
    except ImportError:
        raise SystemExit("studio.space needs scipy: pip install -r requirements.txt")
    m = pr.resolved()
    names = [p["name"] for p in m["parts"]]
    bad = [n for n in list(inside or []) + list(ignore) if n not in names]
    if bad:
        raise SystemExit(f"unknown part(s): {', '.join(bad)}. Parts: {', '.join(names)}")
    meshes = {n: trimesh.load_mesh(pr.view / f"{n}.stl", process=True) for n in names if n not in ignore}
    all_poses, _ = poses(m, pr.root)
    rest = world_matrices(np, m, all_poses[0][1])
    hosts = [n for n in (inside or meshes) if n in meshes]
    cloud = np.vstack([trimesh.transform_points(meshes[n].vertices, rest[n]) for n in hosts])
    hull = trimesh.convex.convex_hull(cloud)
    lo, hi = hull.bounds
    if pitch is None:                                           # about a million cubes, never finer than 0.5 mm
        pitch = max(0.5, round(float(np.prod(hi - lo) / 1.2e6) ** (1 / 3), 2))
    shape = tuple(int(v) for v in np.ceil((hi - lo) / pitch).astype(int) + 2)
    origin = lo - pitch
    room = voxelize(np, np.asarray(hull.triangles), origin, shape, pitch)
    taken = np.zeros(shape, bool)
    done = set()
    for _, joints in all_poses:
        mats = world_matrices(np, m, joints)
        for n, t in meshes.items():
            key = (n, np.round(mats[n], 6).tobytes())
            if key in done:
                continue
            done.add(key)
            taken |= voxelize(np, trimesh.transform_points(t.vertices, mats[n])[t.faces], origin, shape, pitch)
    log(f"  grid {shape[0]} x {shape[1]} x {shape[2]} at {pitch:g} mm, {len(all_poses)} pose(s), {len(done)} part placement(s)")
    # a cube counts as taken if a part's surface passes through it even when its centre is outside: grow by one
    # cube's half diagonal as well as the clearance
    reach = clear + pitch * 0.87
    dist = ndimage.distance_transform_edt(~taken) * pitch
    free = room & (dist > reach)
    return free, origin, pitch, dist - pitch * 0.87, m


AXES = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}


def rotation(np, axis, deg):
    """3 x 3 matrix turning by deg about a model axis ("x", "y", "z")."""
    k = np.array(AXES[axis])
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + s * K + (1 - c) * (K @ K)


def _turned(np, free, margin, R):
    """The free grid and the margin grid as seen from a frame turned by R about the grid's middle. A turned cube
    is free only if every cube it is read from is free, and the grid is first shrunk by one cube, so a place
    found in the turned frame really is free. Returns (free, margin, middle of the old grid, middle of the new)."""
    from scipy import ndimage
    blocked = ndimage.binary_dilation(~free, iterations=1).astype(np.float32)
    side = int(np.ceil(np.linalg.norm(free.shape))) + 2
    ci, co = (np.array(free.shape) - 1) / 2, (np.array([side] * 3) - 1) / 2
    offset = ci - R @ co
    got = ndimage.affine_transform(blocked, R, offset=offset, output_shape=(side,) * 3, order=1, cval=1.0)
    mar = None if margin is None else ndimage.affine_transform(margin.astype(np.float32), R, offset=offset,
                                                              output_shape=(side,) * 3, order=1, cval=0.0)
    return got < 1e-6, mar, ci, co


def place(np, free, origin, pitch, box, near=None, margin=None, clear=0.0, turns=()):
    """Best position of the box in each orientation: its six upright ones, and the same six turned by each
    (axis, degrees) in `turns`. -> [{"size", "centre", "spare_mm", "places", "turn": None or {"axis", "deg"}}],
    roomiest first. `margin` is the distance-to-nearest-part grid; spare is the smallest of it over the box."""
    out = []
    for turn in [None] + list(turns):
        if turn is None:
            R, grid, mar, ci, co = np.eye(3), free, margin, np.zeros(3), np.zeros(3)
        else:
            R = rotation(np, *turn)
            grid, mar, ci, co = _turned(np, free, margin, R)
        if not grid.any():
            continue
        blocked = np.pad((~grid).astype(np.int32), ((1, 0), (1, 0), (1, 0))).cumsum(0).cumsum(1).cumsum(2)
        for size in sorted(set(itertools.permutations([float(v) for v in box]))):
            n = [int(np.ceil(s / pitch - 1e-9)) for s in size]
            if any(a > b for a, b in zip(n, grid.shape)):
                continue
            a, b, c = n
            S = blocked
            total = (S[a:, b:, c:] - S[:-a, b:, c:] - S[a:, :-b, c:] - S[a:, b:, :-c]
                     + S[:-a, :-b, c:] + S[:-a, b:, :-c] + S[a:, :-b, :-c] - S[:-a, :-b, :-c])
            fits = np.argwhere(total == 0)
            if not len(fits):
                continue
            # middle of each candidate, as an index into the original grid (cube k covers k .. k + 1)
            mid = (fits + np.array(n) / 2 - 0.5 - co) @ R.T + ci
            centres = origin + (mid + 0.5) * pitch
            if near is not None:
                score = -np.linalg.norm(centres - np.array(near, float), axis=1)
            else:                                               # the roomiest spot: furthest from everything, at its centre
                at = np.minimum(fits + np.array(n) // 2, np.array(grid.shape) - 1)
                score = mar[at[:, 0], at[:, 1], at[:, 2]]
            best = int(np.argmax(score))
            i, j, k = fits[best]
            spare = float(mar[i:i + a, j:j + b, k:k + c].min()) - clear if mar is not None else 0.0
            out.append({"size": list(size), "centre": [round(float(v), 1) for v in centres[best]],
                        "spare_mm": round(max(spare, 0.0), 1), "places": int(len(fits)),
                        "turn": None if turn is None else {"axis": turn[0], "deg": turn[1]}})
    return sorted(out, key=lambda r: (-r["spare_mm"], r["turn"] is not None))


def scad_line(r, name):
    s, turn = r["size"], r.get("turn")
    spin = f" rotate(a = {turn['deg']:g}, v = {list(AXES[turn['axis']])})".replace(".0", "") if turn else ""
    return f"translate({r['centre']}){spin} cube([{s[0]:g}, {s[1]:g}, {s[2]:g}], center = true);   // {name}"


def space(pr, box=None, name="thing", near=None, inside=None, ignore=(), clear=1.0, pitch=None, picture=True, log=print, turns=()):
    np, trimesh, _ = _libs()
    from scipy import ndimage
    free, origin, pitch, margin, m = free_space(pr, inside, ignore, clear, pitch, log)
    report = {"pitch_mm": pitch, "clear_mm": clear, "free_cm3": round(float(free.sum()) * pitch ** 3 / 1000, 1)}
    log(f"  free room inside: {report['free_cm3']} cm^3 (at least {clear:g} mm from every part, through all motion)")
    if free.any():
        cube = ndimage.distance_transform_cdt(np.pad(free, 1), metric="chessboard")[1:-1, 1:-1, 1:-1]
        k = np.unravel_index(int(np.argmax(cube)), cube.shape)
        side = (2 * int(cube[k]) - 1) * pitch
        at = [round(float(v), 1) for v in origin + (np.array(k) + 0.5) * pitch]
        report["biggest_cube"] = {"side_mm": round(side, 1), "centre": at}
        log(f"  biggest cube that fits: {side:.1f} mm, centred at {at}")
    if box:
        found = place(np, free, origin, pitch, box, near, margin, clear, turns) if free.any() else []
        report["box"] = {"name": name, "size": list(box), "places": found}
        if not found:
            log(f"  NO ROOM for {name} ({box[0]:g} x {box[1]:g} x {box[2]:g} mm) in any orientation with {clear:g} mm clearance")
        for r in found[:8]:
            s = r["size"]
            turned = f", turned {r['turn']['deg']:g} deg about {r['turn']['axis'].upper()}" if r["turn"] else ""
            log(f"  {name} fits as {s[0]:g} x {s[1]:g} x {s[2]:g} (x, y, z){turned}, centred at {r['centre']}, {r['spare_mm']:g} mm to spare"
                f" beyond the clearance ({r['places']} position(s))")
            log(f"      {scad_line(r, name)}")
        if len(found) > 8:
            log(f"  and {len(found) - 8} more orientation(s) in out/space.json")
        if found and picture:
            from .scene import shoot
            try:
                best = found[0]
                stl = pr.out / "scene" / "space-box.stl"
                stl.parent.mkdir(parents=True, exist_ok=True)
                b = trimesh.creation.box(extents=best["size"])
                if best["turn"]:
                    spin = np.eye(4)
                    spin[:3, :3] = rotation(np, best["turn"]["axis"], best["turn"]["deg"])
                    b.apply_transform(spin)
                b.apply_translation(best["centre"])
                b.export(stl)
                items = [{"stl": stl, "color": "#20c040"}] + [
                    {"stl": pr.view / f"{p['name']}.stl", "color": p.get("color", "#b8bcc4"), "alpha": 0.3}
                    for p in m["parts"] if p["name"] not in ignore]
                png = shoot(pr, items, pr.out / "space.png")
                report["picture"] = png.relative_to(pr.root).as_posix()
                log(f"  picture of the best place: {report['picture']} (parts at rest)")
            except Exception as e:
                log(f"  note: no picture ({str(e).splitlines()[0]})")
    (pr.out / "space.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("--box", nargs=3, type=float, metavar=("X", "Y", "Z"), help="size of the thing to place, mm")
    ap.add_argument("--name", default="thing", help="what it is (for the output)")
    ap.add_argument("--near", nargs=3, type=float, metavar=("X", "Y", "Z"), help="prefer the place closest to this point")
    ap.add_argument("--inside", nargs="+", metavar="PART", help="the parts whose outline counts as inside (default: all)")
    ap.add_argument("--ignore", nargs="+", default=[], metavar="PART", help="parts to treat as not there")
    ap.add_argument("--clear", type=float, default=1.0, help="room to leave round every part, mm (default 1)")
    ap.add_argument("--pitch", type=float, help="cube size, mm (default: about a million cubes)")
    ap.add_argument("--turn", nargs="+", metavar=("AXIS", "DEG"), help="also try the box turned about a model axis: "
                    "--turn z (every 15 degrees), --turn z 30, --turn z 20 45 (those angles)")
    ap.add_argument("--no-picture", action="store_true")
    a = ap.parse_args()
    turns = []
    if a.turn:
        axis, rest = a.turn[0].lower(), a.turn[1:]
        try:
            angles = [float(v) for v in rest]
        except ValueError:
            angles = None
        if axis not in AXES or angles is None or any(not 0 < v < 180 for v in angles):
            ap.error("--turn takes an axis (x, y or z) and angles between 0 and 180, e.g. --turn z 30")
        step = angles[0] if len(angles) == 1 else None
        if not angles:
            step = 15.0
        turns = [(axis, v) for v in ([step * i for i in range(1, int(89.999 // step) + 1)] if step else angles)]
    pr = Project(a.project)
    try:
        export(pr, log=lambda s: None)
        r = space(pr, a.box, a.name, a.near, a.inside, a.ignore, a.clear, a.pitch, not a.no_picture, turns=turns)
    except Exception as e:
        print(f"SPACE FAILED TO RUN\n{e}", file=sys.stderr)
        return 2
    return 1 if a.box and not r["box"]["places"] else 0


if __name__ == "__main__":
    sys.exit(main())
