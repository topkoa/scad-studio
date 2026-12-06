"""Design checks on the exported meshes: do parts run into each other anywhere in their travel, and can each
part be printed?

    python -m studio.check [--project DIR] [--no-export]

Collisions: every pair of parts is intersected (real boolean, manifold3d) at rest and with each joint (or, for
models with control software, each actuator) at its ends and middle; with three or fewer of them, at every
combination of ends too. More than `check.overlap_mm3` (default 0.5 mm^3) of shared volume fails. Pairs meant
to press together go in the manifest as "allow_overlap": [["a", "b"], ...]. A part marked "flexure": true (the
strip of a living hinge) is left out of the collision test and the wall measurement: it bends, and is thin on
purpose.

Printability, for every part not marked "kind": "bought": the mesh is closed, is one body, fits the bed, and
has no wall thinner than "min_wall" (default 0.8 mm; python -m studio.walls for the details and the options).

Tool access, for every spot in the manifest's "access" list: a straight tool reaches it without passing through
a part. {"name", "at": point(s), "from": direction the tool comes from, "tool_d": 6, "tool_len": 80,
"without": [parts not fitted yet], "step": assembly step it is done in (parts of later steps are left out),
"pose": {joint: value}, "part": the part the spots ride on}.

Insertion, for every entry in the manifest's "insertion" list: the named parts are slid out of their place
along a straight line (or a path of several legs) and must not pass through anything on the way.
{"name", "parts": [...], "dir": direction they come OUT, "distance": mm, or "path": [offsets from home, going
outward], "every": 1 (mm between tests), "start": 0 (mm from home before testing begins, for a snap or press
fit), "without", "step", "pose", "part": a part the direction turns with}.

Every overlap is reported with where it is, and drawn in red in out/check/.

What this does NOT prove: that a wall is strong enough (only that it is thick enough to print), holes that stop short, access to fasteners nobody declared, or whether a captive part can
actually be put in. Look at those with a cut view (viewer) or renders when a part's shape changes.
"""
import itertools
import json
import shutil
import sys
import time

from . import filaments as F
from .export import export
from .project import Project, args, follow
from .sim.rig import Rig


def _libs():
    try:
        import manifold3d
        import numpy
        import trimesh
    except ImportError as e:
        raise SystemExit(f"studio.check needs numpy, trimesh and manifold3d ({e.name} is missing): pip install -r requirements.txt")
    return numpy, trimesh, manifold3d


def joint_matrix(np, j, value):
    m = np.eye(4)
    axis = np.array(j["axis"], float)
    axis /= np.linalg.norm(axis)
    if j["type"] == "prismatic":
        m[:3, 3] = axis * value
        return m
    a = np.radians(value)
    x, y, z = axis
    c, s, t = np.cos(a), np.sin(a), 1 - np.cos(a)
    r = np.array([[t * x * x + c, t * x * y - s * z, t * x * z + s * y],
                  [t * x * y + s * z, t * y * y + c, t * y * z - s * x],
                  [t * x * z - s * y, t * y * z + s * x, t * z * z + c]])
    o = np.array(j["origin"], float)
    m[:3, :3] = r
    m[:3, 3] = o - r @ o
    if j["type"] == "screw":                           # turns, and moves along the axis by `lead` mm for every turn
        m[:3, 3] += axis * float(j["lead"]) * value / 360
    return m


def joints_of(part):
    """A part's joints as a list: "joint" may be one joint or several (a ball joint is two or three turns about one point)."""
    j = part.get("joint")
    return [] if not j else j if isinstance(j, list) else [j]


def world_matrices(np, m, joints):
    """4x4 per part: the same parent chain and joint maths as the viewer."""
    by = {p["name"]: p for p in m["parts"]}
    out = {}

    def w(name):
        if name not in out:
            p = by[name]
            local = np.eye(4)
            for j in joints_of(p):                             # a list of joints: the first is nearest the parent
                local = local @ joint_matrix(np, j, joints[j["id"]])
            out[name] = (w(p["parent"]) @ local) if p.get("parent") else local
        return out[name]
    for n in by:
        w(n)
    return out


def poses(m, root):
    """[(label, joint values)]: the drivers (free joints, or actuators) at rest, at each end and middle, and combined ends."""
    jdefs = m.get("joints", {})
    rest = {k: d.get("rest", d["min"]) for k, d in jdefs.items()}
    coupled = {c["joint"] for c in m.get("coupled", [])}
    notes = []
    if m.get("control") and m.get("actuators"):
        rig = Rig(m, root)
        if rig.error:
            notes.append("control code failed to load, so actuator-driven poses use the straight-line maps only")
        drivers = {a["id"]: a["range"] for a in m["actuators"]}

        def solve(vals):
            rig.values.update(vals)
            return rig.joints()
        base = dict(rig.values)
    else:
        drivers = {k: [d["min"], d["max"]] for k, d in jdefs.items() if k not in coupled and not d.get("driven")}
        if any(d.get("driven") for d in jdefs.values()):
            notes.append('joints marked "driven" (model/kinematics.js) stay at rest here: their poses are not checked')

        def solve(vals):
            j = {**rest, **vals}
            for c in m.get("coupled", []):
                j[c["joint"]] = follow(c, j[c["from"]])
            return j
        base = {k: rest[k] for k in drivers}
    out = [("rest", solve(base))]
    for k, (lo, hi) in drivers.items():
        for label, v in (("min", lo), ("mid", (lo + hi) / 2), ("max", hi)):
            out.append((f"{k}={v:g} ({label})", solve({**base, k: v})))
        steps = int(jdefs.get(k, {}).get("check_steps", 0))       # gears and the like: many positions, to catch teeth that clash between the ends
        for i in range(1, steps):
            v = lo + (hi - lo) * i / steps
            if abs(v - (lo + hi) / 2) > 1e-9:
                out.append((f"{k}={v:g}", solve({**base, k: v})))
    if 2 <= len(drivers) <= 3:
        keys = list(drivers)
        for combo in itertools.product(*[drivers[k] for k in keys]):
            out.append((", ".join(f"{k}={v:g}" for k, v in zip(keys, combo)), solve({**base, **dict(zip(keys, combo))})))
    return out, notes


def pose_of(m, extra=None):
    """Joint values at rest, with `extra` on top and coupled joints following."""
    jdefs = m.get("joints", {})
    joints = {**{k: d.get("rest", d["min"]) for k, d in jdefs.items()}, **(extra or {})}
    for c in m.get("coupled", []):
        joints[c["joint"]] = follow(c, joints[c["from"]])
    return joints


def not_fitted(m, entry):
    """Parts to leave out for an access or insertion entry: its "without", and with "step": n (counted from 1)
    every part that is only fitted in a later assembly step."""
    out = set(entry.get("without", []))
    steps = m.get("steps", [])
    n = entry.get("step")
    if n and steps:
        early = {p for s in steps[:n] for p in s.get("parts", [])}
        out |= {p for s in steps[n:] for p in s.get("parts", [])} - early
    return out


def where(cut):
    """Centre and size of an overlap (of its biggest piece: slivers elsewhere would blur it), rounded for reading."""
    pieces = cut.decompose() if hasattr(cut, "decompose") else [cut]
    b = max(pieces or [cut], key=lambda c: c.volume()).bounding_box()
    return ([round((b[i] + b[i + 3]) / 2, 1) for i in range(3)], [round(b[i + 3] - b[i], 1) for i in range(3)])


def local(np, matrix, point):
    """A point of the posed model, in the frame of the part with this matrix (its OpenSCAD coordinates)."""
    return [round(float(v), 2) for v in (np.linalg.inv(matrix) @ np.array([*point, 1.0]))[:3]]


def publish(pr, np, trimesh, m, found, problems, poses_checked):
    """out/view/findings/: what the check found, with where, for the viewer to pin on the model."""
    dst = pr.view / "findings.new"
    shutil.rmtree(dst, ignore_errors=True)
    dst.mkdir(parents=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    rows = []
    for i, f in enumerate(found, 1):
        row = {k: v for k, v in f.items() if k != "solid"}
        if row.get("pose"):
            row["pose"] = {k: round(float(v), 4) for k, v in row["pose"].items()}
        if f.get("solid") is not None:
            try:
                real = [c for c in f["solid"].decompose() if c.volume() > 0.01]     # not the films where two faces only touch
                save_solid(np, trimesh, type(f["solid"]).compose(real) if real else f["solid"], dst / f"overlap-{i}.stl")
                row["overlap"] = f"/view/findings/overlap-{i}.stl?v={stamp}"
            except Exception:
                pass
        rows.append(row)
    out = {"id": stamp, "made": time.strftime("%Y-%m-%d %H:%M:%S"), "passed": not problems, "problems": rows,
           "count": len(problems), "poses_checked": poses_checked,
           "versions": {p["name"]: str(p.get("mesh", "")).rpartition("?v=")[2] for p in m["parts"]}}
    (dst / "findings.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    live = pr.view / "findings"
    shutil.rmtree(live, ignore_errors=True)
    dst.replace(live)


def flexures(m):
    """Names of the parts marked "flexure": true: thin strips that bend (a living hinge), drawn as stiff links."""
    return {p["name"] for p in m["parts"] if p.get("flexure")}


def allowed_pairs(m):
    """Pairs of parts whose overlap is not a collision: those in "allow_overlap", and a flexure with anything
    (a bending strip is drawn as a stiff link, so it cuts into the parts it joins)."""
    names = [p["name"] for p in m["parts"]]
    return ({frozenset(p) for p in m.get("allow_overlap", [])}
            | {frozenset((f, n)) for f in flexures(m) for n in names if n != f})


def clashes(np, m, solids, joints, allowed=(), limit=0.5, only=None):
    """[(a, b, mm^3, overlap solid)] for every pair of parts that share volume at these joint values."""
    mats = world_matrices(np, m, joints)
    posed = {n: solids[n].transform(mats[n][:3, :]) for n in solids}
    boxes = {n: posed[n].bounding_box() for n in posed}
    out = []
    for a, b in itertools.combinations(posed, 2):
        if frozenset((a, b)) in allowed or (only and a not in only and b not in only):
            continue
        ba, bb = boxes[a], boxes[b]
        if any(ba[i] > bb[i + 3] or bb[i] > ba[i + 3] for i in range(3)):
            continue
        cut = posed[a] ^ posed[b]
        v = cut.volume()
        if v > limit:
            out.append((a, b, v, cut))
    return out


def insertion(np, manifold3d, m, solids, allowed, limit, soft=(), found=None):
    """Can each group of parts be put in? Slide it out along its path and test it against everything else.
    Returns (rows for the report, problems, notes)."""
    rows, problems, notes = [], [], []
    for ins in m.get("insertion", []):
        pose = pose_of(m, ins.get("pose"))
        mats = world_matrices(np, m, pose)
        skip = not_fitted(m, ins)
        moving = [n for n in ins["parts"] if n in solids]
        fixed = {n: solids[n].transform(mats[n][:3, :]) for n in solids if n not in moving and n not in skip}
        boxes = {n: s.bounding_box() for n, s in fixed.items()}
        turn = mats[ins["part"]][:3, :3] if ins.get("part") else np.eye(3)
        if ins.get("path"):
            legs = [np.zeros(3)] + [turn @ np.array(p, float) for p in ins["path"]]
        else:
            d = np.array(ins["dir"], float)
            legs = [np.zeros(3), turn @ (d / np.linalg.norm(d) * ins["distance"])]
        every, start = max(ins.get("every", 1), 0.05), ins.get("start", 0)
        stops, run = [], 0.0                                   # (distance along the path, offset from home)
        for p, q in zip(legs, legs[1:]):
            length = float(np.linalg.norm(q - p))
            for k in range(1, max(int(np.ceil(length / every)), 1) + 1):
                t = min(k * every, length)
                if run + t >= max(start, every) - 1e-9:
                    stops.append((run + t, p + (q - p) * (t / length if length else 0)))
            run += length
        hits = {}                                               # (mover, blocker): [mm^3, first, last, centre]
        for dist, off in stops:
            shift = np.hstack([np.eye(3), off.reshape(3, 1)])
            for a in moving:
                s = solids[a].transform(mats[a][:3, :]).transform(shift)
                sb = s.bounding_box()
                for b, f in fixed.items():
                    if frozenset((a, b)) in allowed:
                        continue
                    fb = boxes[b]
                    if any(sb[i] > fb[i + 3] or fb[i] > sb[i + 3] for i in range(3)):
                        continue
                    cut = s ^ f
                    v = cut.volume()
                    if v > limit:
                        h = hits.setdefault((a, b), [0, dist, dist, None])
                        h[2] = dist
                        if v > h[0]:
                            h[0], h[3] = v, where(cut)[0]
        for (a, b), (v, first, last, at) in hits.items():
            text = (f"insertion {ins['name']!r}: {a} passes through {b} between {first:g} and {last:g} mm out "
                    f"(up to {v:.1f} mm^3, around {at})")
            (notes if a in soft or b in soft else problems).append(text + (" - one of them is flexible" if a in soft or b in soft else ""))
            if found is not None and not (a in soft or b in soft):
                found.append({"kind": "insertion", "text": text, "part": b, "at": local(np, mats[b], at), "parts": [a, b], "pose": pose})
            rows.append({"name": ins["name"], "part": a, "blocked_by": b, "from_mm": round(first, 2), "to_mm": round(last, 2),
                         "mm3": round(v, 2), "at": at})
        rows.append({"name": ins["name"], "summary": (f"{', '.join(moving)} clear along {run:g} mm" if not hits else
                                                      f"{', '.join(moving)} BLOCKED ({len(hits)} clash(es) along {run:g} mm)")})
    return rows, problems, notes


def access(np, trimesh, manifold3d, m, solids, found=None):
    """Tool access: for each spot in the manifest's "access" list, a straight tool (a cylinder tool_d wide and
    tool_len long, coming from the "from" direction) must reach the spot without passing through any part.
    Returns (rows for the report, problems)."""
    rows, problems = [], []
    for a in m.get("access", []):
        pts = a["at"]
        if pts and not isinstance(pts[0], (list, tuple)):
            pts = [pts]
        d = np.array(a["from"], float)
        d /= np.linalg.norm(d)
        tool_d, length, start = a.get("tool_d", 6), a.get("tool_len", 80), a.get("start", 0.3)
        pose = pose_of(m, a.get("pose"))
        mats = world_matrices(np, m, pose)
        skip = not_fitted(m, a)
        posed = {n: solids[n].transform(mats[n][:3, :]) for n in solids if n not in skip}
        carrier = mats[a["part"]] if a.get("part") else np.eye(4)
        turn = trimesh.geometry.align_vectors([0, 0, 1], d)
        blocked = 0
        for i, p in enumerate(pts, 1):
            place = carrier @ trimesh.transformations.translation_matrix(p) @ turn @ trimesh.transformations.translation_matrix([0, 0, start])
            tool = manifold3d.Manifold.cylinder(length, tool_d / 2, tool_d / 2, 48).transform(place[:3, :])
            hits = []
            for n, s in posed.items():
                cut = tool ^ s
                if cut.volume() > 0.5:
                    near = cut.transform(np.linalg.inv(place)[:3, :]).bounding_box()[2] + start       # how far out the tool first meets it
                    hits.append((n, round(float(near), 1)))
            if hits:
                blocked += 1
                problems.append(f"access {a['name']!r}, spot {i} at {[round(float(v), 1) for v in p]}: a {tool_d:g} mm tool is blocked by "
                                + ", ".join(f"{n} ({near:g} mm out)" for n, near in sorted(hits, key=lambda h: h[1])))
                if found is not None:                       # the pin rides on the part the spot is on, or else on what is in the way
                    on = a.get("part") or min(hits, key=lambda h: h[1])[0]
                    spot = [round(float(v), 2) for v in p] if a.get("part") else local(np, mats[on], p)
                    found.append({"kind": "access", "text": problems[-1], "part": on, "at": spot, "parts": [n for n, _ in hits], "pose": pose})
            rows.append({"name": a["name"], "spot": i, "at": list(p), "blocked_by": [{"part": n, "from_mm": near} for n, near in hits]})
        rows.append({"name": a["name"], "summary": f"{len(pts) - blocked} of {len(pts)} spot(s) clear for a {tool_d:g} mm tool, {length:g} mm long"})
    return rows, problems


def load(pr, m):
    """(trimesh meshes, manifold solids) of every part in out/view, by name."""
    np, trimesh, manifold3d = _libs()
    meshes, solids = {}, {}
    for p in m["parts"]:
        t = trimesh.load_mesh(pr.view / f"{p['name']}.stl", process=True)
        meshes[p["name"]] = t
        solids[p["name"]] = manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(t.vertices, np.float32),
                                                                 tri_verts=np.asarray(t.faces, np.uint32)))
    return meshes, solids


def save_solid(np, trimesh, solid, path):
    mesh = solid.to_mesh()
    path.parent.mkdir(parents=True, exist_ok=True)
    trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=False).export(path)
    return path


def picture(pr, np, trimesh, m, joints, a, b, cut, log=print):
    """out/check/overlap-a-b.png: the two parts see-through, what they share in red."""
    from .scene import shoot
    try:
        folder = pr.out / "check"
        red = save_solid(np, trimesh, cut, folder / f"overlap-{a}-{b}.stl")
        mats = world_matrices(np, m, joints)
        color = {p["name"]: p.get("color", "#b8bcc4") for p in m["parts"]}
        items = [{"stl": red, "color": "#ff2020"}] + [
            {"stl": pr.view / f"{n}.stl", "matrix": mats[n], "color": color[n], "alpha": 0.35} for n in (a, b)]
        at, size = where(cut)
        return shoot(pr, items, folder / f"overlap-{a}-{b}.png", look_at=at, distance=max(60, 8 * max(size)))
    except Exception as e:                              # the picture is a help, never the reason a check fails
        log(f"  note: no picture of the {a} / {b} overlap ({str(e).splitlines()[0]})")
        return None


def check(pr, log=print, pictures=True):
    np, trimesh, manifold3d = _libs()
    m = pr.resolved()
    limit = (m.get("check") or {}).get("overlap_mm3", 0.5)
    allowed = allowed_pairs(m)
    problems, report, found = [], {"parts": {}, "collisions": []}, []
    meshes, solids = load(pr, m)
    stale = pr.out / "check"
    if stale.exists():
        for f in stale.glob("overlap-*"):
            f.unlink()
    for p in m["parts"]:
        n = p["name"]
        t = meshes[n]
        size = [round(float(v), 2) for v in t.extents]
        row = {"size_mm": size, "volume_cm3": round(float(abs(t.volume)) / 1000, 2)}
        if p.get("kind") != "bought" and p.get("print") is not False:
            bodies = len(t.split(only_watertight=False))
            bed = m.get("bed")
            row.update(watertight=bool(t.is_watertight), bodies=bodies,
                       fits_bed=bool(all(a <= b for a, b in zip(sorted(size), sorted(bed)))) if bed else None)
            if not t.is_watertight:
                problems.append(f"{n}: mesh is not closed (not printable as it is)")
            if bodies != 1 and "print_with" not in p:      # an inlay (lettering) may be many islands: its host holds them
                problems.append(f"{n}: {bodies} separate bodies (a floating piece, or parts that only touch at an edge)")
            if row["fits_bed"] is False:
                problems.append(f"{n}: {size} mm does not fit the bed {bed}")
        if solids[n].is_empty():
            problems.append(f"{n}: not a valid solid, so its collisions can't be checked")
        found += [{"kind": "part", "text": t, "part": n, "at": None} for t in problems[len(found):]]
        report["parts"][n] = row
    all_poses, notes = poses(m, pr.root)
    worst = {}
    for label, joints in all_poses:
        for a, b, v, cut in clashes(np, m, solids, joints, allowed, limit):
            if v > worst.get((a, b), (0,))[0]:
                worst[(a, b)] = (v, label, joints, cut)
    fil = {p["name"]: m.get("filaments", {}).get(p.get("filament")) for p in m["parts"]}
    flexible = {n for n in fil if F.flexible(fil[n])} | {p["name"] for p in m["parts"] if p.get("flexible") is True}   # a bought O-ring has no filament
    for (a, b), (v, label, joints, cut) in worst.items():
        soft = [n for n in (a, b) if n in flexible]
        at, size = where(cut)
        row = {"a": a, "b": b, "mm3": round(v, 2), "pose": label, "flexible": bool(soft), "at": at, "size_mm": size}
        if soft:                                   # a flexible part pressed against something is squeezed, not broken
            notes.append(f"{soft[0]} is flexible: squeezed by {v:.1f} mm^3 against {b if soft[0] == a else a} at {label} "
                         "(fine if that is the intended fit, e.g. a seal or a pad)")
        else:
            png = picture(pr, np, trimesh, m, joints, a, b, cut, log) if pictures else None
            if png:
                row["picture"] = png.relative_to(pr.root).as_posix()
            text = f"{a} and {b} overlap by {v:.1f} mm^3 at {label}: around {at}, a region {size[0]:g} x {size[1]:g} x {size[2]:g} mm"
            problems.append(text + (f" (picture: {row['picture']})" if png else ""))
            mat = world_matrices(np, m, joints)[a]                          # pinned on the first part, in its own frame
            found.append({"kind": "collision", "text": text, "part": a, "at": local(np, mat, at), "size_mm": max(size), "parts": [a, b],
                          "pose": joints, "pose_label": label, "solid": cut.transform(np.linalg.inv(mat)[:3, :])})
        report["collisions"].append(row)
    reach, blocked = access(np, trimesh, manifold3d, m, solids, found)
    problems += blocked
    from .walls import walls                     # here, not at the top: walls imports this module
    said = []
    thickness, thin = walls(pr, pictures=pictures, log=said.append, loaded=(meshes, solids))
    problems += thin
    for row in thickness:
        for r in row.get("thin", [])[:8]:
            found.append({"kind": "wall", "part": row["part"], "at": r["at"], "size_mm": max(r["size_mm"]),
                          "text": f"{row['part']}: wall {r['typical_mm']:g} mm thick (under {row['min_wall']:g}; {r['thinnest_mm']:g} at its thinnest), "
                                  f"a patch of about {r['area_mm2']:g} mm^2"})
    slides, stuck, squeezed = insertion(np, manifold3d, m, solids, allowed, limit, flexible, found)
    problems += stuck
    notes += squeezed
    for f in sorted(flexures(m)):
        notes.append(f"{f} is a flexure (a strip that bends): it is drawn as a stiff link, so what it touches is not checked. "
                     "The parts it joins are still checked against each other")
    report.update(poses_checked=len(all_poses), walls=thickness, access=[r for r in reach if "spot" in r],
                  insertion=[r for r in slides if "part" in r], notes=notes, problems=problems)
    (pr.out / "check.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    try:
        publish(pr, np, trimesh, m, found, problems, len(all_poses))
    except Exception as e:                              # the viewer's copy is a help, never the reason a check fails
        log(f"  note: the problems could not be written for the viewer ({str(e).splitlines()[0]})")
    for n, row in report["parts"].items():
        log(f"  {n}: {row['size_mm']} mm, {row['volume_cm3']} cm^3" + ("" if "bodies" not in row else
            f", {'closed' if row['watertight'] else 'OPEN'}, {row['bodies']} {'body' if row['bodies'] == 1 else 'bodies'}"))
    log(f"  {len(all_poses)} pose(s) checked for collisions")
    for r in reach:
        if "summary" in r:
            log(f"  tool access, {r['name']}: {r['summary']}")
    for r in slides:
        if "summary" in r:
            log(f"  insertion, {r['name']}: {r['summary']}")
    for line in said:
        log(line.replace("  ", "  walls, ", 1) if not line.startswith("      ") else line)
    for n in notes:
        log(f"  note: {n}")
    return problems


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("--no-export", action="store_true", help="check out/view as it is")
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        if not a.no_export:
            export(pr, log=lambda s: None)
        problems = check(pr)
    except Exception as e:
        print(f"CHECK FAILED TO RUN\n{e}", file=sys.stderr)
        return 2
    for p in problems:
        print(f"PROBLEM: {p}")
    print("all checks pass" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
