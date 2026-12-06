"""Design checks on the exported meshes: do parts run into each other anywhere in their travel, and can each
part be printed?

    python -m studio.check [--project DIR] [--no-export]

Collisions: every pair of parts is intersected (real boolean, manifold3d) at rest and with each joint (or, for
models with control software, each actuator) at its ends and middle; with three or fewer of them, at every
combination of ends too. More than `check.overlap_mm3` (default 0.5 mm^3) of shared volume fails. Pairs meant
to press together go in the manifest as "allow_overlap": [["a", "b"], ...].

Printability, for every part not marked "kind": "bought": the mesh is closed, is one body, and fits the bed.

What this does NOT prove: wall thickness, holes that stop short, tool access, or whether a captive part can
actually be put in. Look at those with a cut view (viewer) or renders when a part's shape changes.
"""
import itertools
import json
import sys

from . import filaments as F
from .export import export
from .project import Project, args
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
    return m


def world_matrices(np, m, joints):
    """4x4 per part: the same parent chain and joint maths as the viewer."""
    by = {p["name"]: p for p in m["parts"]}
    out = {}

    def w(name):
        if name not in out:
            p = by[name]
            local = joint_matrix(np, p["joint"], joints[p["joint"]["id"]]) if p.get("joint") else np.eye(4)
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
                j[c["joint"]] = j[c["from"]] * c.get("ratio", 1) + c.get("offset", 0)
            return j
        base = {k: rest[k] for k in drivers}
    out = [("rest", solve(base))]
    for k, (lo, hi) in drivers.items():
        for label, v in (("min", lo), ("mid", (lo + hi) / 2), ("max", hi)):
            out.append((f"{k}={v:g} ({label})", solve({**base, k: v})))
    if 2 <= len(drivers) <= 3:
        keys = list(drivers)
        for combo in itertools.product(*[drivers[k] for k in keys]):
            out.append((", ".join(f"{k}={v:g}" for k, v in zip(keys, combo)), solve({**base, **dict(zip(keys, combo))})))
    return out, notes


def check(pr, log=print):
    np, trimesh, manifold3d = _libs()
    m = pr.resolved()
    limit = (m.get("check") or {}).get("overlap_mm3", 0.5)
    allowed = {frozenset(p) for p in m.get("allow_overlap", [])}
    meshes, solids, problems, report = {}, {}, [], {"parts": {}, "collisions": []}
    for p in m["parts"]:
        n = p["name"]
        t = trimesh.load_mesh(pr.view / f"{n}.stl", process=True)
        meshes[n] = t
        solids[n] = manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(t.vertices, np.float32),
                                                         tri_verts=np.asarray(t.faces, np.uint32)))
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
        report["parts"][n] = row
    all_poses, notes = poses(m, pr.root)
    worst = {}
    for label, joints in all_poses:
        mats = world_matrices(np, m, joints)
        posed = {n: solids[n].transform(mats[n][:3, :]) for n in solids}
        boxes = {n: posed[n].bounding_box() for n in posed}
        for a, b in itertools.combinations(posed, 2):
            if frozenset((a, b)) in allowed:
                continue
            ba, bb = boxes[a], boxes[b]
            if any(ba[i] > bb[i + 3] or bb[i] > ba[i + 3] for i in range(3)):
                continue
            v = (posed[a] ^ posed[b]).volume()
            if v > limit and v > worst.get((a, b), (0, ""))[0]:
                worst[(a, b)] = (v, label)
    fil = {p["name"]: m.get("filaments", {}).get(p.get("filament")) for p in m["parts"]}
    for (a, b), (v, label) in worst.items():
        soft = [n for n in (a, b) if F.flexible(fil[n])]
        if soft:                                   # a flexible part pressed against something is squeezed, not broken
            notes.append(f"{soft[0]} is flexible: squeezed by {v:.1f} mm^3 against {b if soft[0] == a else a} at {label} "
                         "(fine if that is the intended fit, e.g. a seal or a pad)")
        else:
            problems.append(f"{a} and {b} overlap by {v:.1f} mm^3 at {label}")
        report["collisions"].append({"a": a, "b": b, "mm3": round(v, 2), "pose": label, "flexible": bool(soft)})
    report.update(poses_checked=len(all_poses), notes=notes, problems=problems)
    (pr.out / "check.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    for n, row in report["parts"].items():
        log(f"  {n}: {row['size_mm']} mm, {row['volume_cm3']} cm^3" + ("" if "bodies" not in row else
            f", {'closed' if row['watertight'] else 'OPEN'}, {row['bodies']} {'body' if row['bodies'] == 1 else 'bodies'}"))
    log(f"  {len(all_poses)} pose(s) checked for collisions")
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
