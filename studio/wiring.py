"""Cables: how long each one must be, whether its route is clear, and a wiring table.

    python -m studio.wiring [--project DIR]

In the manifest:

  "cables": [{"name": "servo lead", "d": 3,                   # outside diameter of the cable or bundle, mm
              "from": "controller", "to": "servo",            # what it joins (free text, for the table)
              "path": [[x, y, z], ..., {"at": [x, y, z], "part": "lid"}],   # along its centre line; or "$name"
              "slack": 15,                                    # spare length to add, mm (default 10 % of the route)
              "extra": 10,                                    # for stripping and terminating both ends, mm
              "through": ["grommet"],                         # parts it is meant to pass through
              "open_end": true}]                              # the last point is outside the model: no length past it is known
  "connections": [{"from": "controller GP0", "to": "driver IN1", "cable": "signal lead", "wire": "yellow", "signal": "step"}]

A path point written {"at", "part"} rides on that part, so a cable that crosses a joint is measured at every
pose the collision check uses: its longest route decides the cut length, and the difference between longest and
shortest is the loop it has to take up somewhere.

Checked: the cable, as a tube of its diameter, against every part at every pose (the two ends, where it plugs
in, are left out over one diameter). A route through solid plastic needs a wire_channel (electrics.scad) or a
notch. Not checked: bend radius, whether the connector fits through the gaps, cables against each other.

Writes out/wiring/wiring.md and wiring.json. Exit 1 when a route is blocked.
"""
import json
import math
import sys

from .check import _libs, load, poses, where, world_matrices
from .export import export
from .project import Project, args


def _points(np, path, mats):
    out = []
    for p in path:
        if isinstance(p, dict):
            out.append((mats[p["part"]] @ np.array([*p["at"], 1.0]))[:3])
        else:
            out.append(np.array(p, float))
    return out


def _tube(np, trimesh, manifold3d, pts, d, trim):
    """The cable as one solid: a cylinder per leg, a ball at each bend; `trim` mm left off each end."""
    pts = [p.copy() for p in pts]
    for end, nxt in ((0, 1), (-1, -2)):
        leg = pts[nxt] - pts[end]
        n = float(np.linalg.norm(leg))
        if n > trim + 0.5:
            pts[end] = pts[end] + leg / n * trim
    solid = None
    for a, b in zip(pts, pts[1:]):
        leg = b - a
        n = float(np.linalg.norm(leg))
        if n < 1e-6:
            continue
        place = trimesh.transformations.translation_matrix(a) @ trimesh.geometry.align_vectors([0, 0, 1], leg / n)
        c = manifold3d.Manifold.cylinder(n, d / 2, d / 2, 24).transform(place[:3, :])
        solid = c if solid is None else solid + c
    for p in pts[1:-1]:
        solid = solid + manifold3d.Manifold.sphere(d / 2, 24).translate([float(v) for v in p])
    return solid


def wiring(pr, log=print):
    np, trimesh, manifold3d = _libs()
    m = pr.resolved()
    cables = m.get("cables", [])
    if not cables and not m.get("connections"):
        log('  no "cables" or "connections" in the manifest')
        return {"cables": [], "connections": []}, []
    _, solids = load(pr, m)
    all_poses, _ = poses(m, pr.root)
    limit = (m.get("check") or {}).get("overlap_mm3", 0.5)
    rows, problems = [], []
    for c in cables:
        d = c.get("d", 2)
        lengths, hits = [], {}
        moving = any(isinstance(p, dict) for p in c["path"])
        for label, joints in (all_poses if moving or len(all_poses) > 1 else all_poses[:1]):
            mats = world_matrices(np, m, joints)
            pts = _points(np, c["path"], mats)
            lengths.append((sum(float(np.linalg.norm(b - a)) for a, b in zip(pts, pts[1:])), label))
            tube = _tube(np, trimesh, manifold3d, pts, d, c.get("end_clear", d))
            if tube is None:
                continue
            for n, s in solids.items():
                if n in c.get("through", []):
                    continue
                cut = tube ^ s.transform(mats[n][:3, :])
                v = cut.volume()
                if v > limit and v > hits.get(n, (0,))[0]:
                    hits[n] = (v, label, where(cut)[0])
        longest, at_pose = max(lengths)
        shortest = min(lengths)[0]
        slack = c.get("slack", round(longest * 0.1))
        need = longest + slack + c.get("extra", 0)
        cut_to = int(math.ceil(need / 5) * 5)
        row = {"name": c["name"], "d": d, "from": c.get("from", ""), "to": c.get("to", ""), "route_mm": round(longest, 1),
               "slack_mm": slack, "extra_mm": c.get("extra", 0), "cut_mm": cut_to, "wires": c.get("wires"),
               "note": c.get("note", ""), "open_end": bool(c.get("open_end")), "blocked_by": []}
        text = f"  {c['name']}: route {longest:.0f} mm + {slack:g} slack + {c.get('extra', 0):g} for the ends = cut {cut_to} mm"
        if longest - shortest > 0.5:
            row.update(shortest_mm=round(shortest, 1), longest_at=at_pose, take_up_mm=round(longest - shortest, 1))
            text += f"; moves: {shortest:.0f} to {longest:.0f} mm (longest at {at_pose}), so {longest - shortest:.0f} mm of loop to take up"
            if slack < 0.1 * (longest - shortest):
                problems.append(f"cable {c['name']!r}: crosses a moving joint with almost no slack: it will be pulled tight at {at_pose}")
        if c.get("open_end"):
            text += " (plus whatever it needs outside the model)"
        log(text)
        for n, (v, label, at) in hits.items():
            row["blocked_by"].append({"part": n, "mm3": round(v, 1), "pose": label, "at": at})
            problems.append(f"cable {c['name']!r} ({d:g} mm) runs through {n} around {at} at {label} ({v:.0f} mm^3): "
                            "move the route, or cut a channel or notch for it")
        rows.append(row)
    names = {c["name"] for c in cables}
    for k in m.get("connections", []):
        if k.get("cable") and k["cable"] not in names:
            problems.append(f"connection {k.get('from')} to {k.get('to')}: cable {k['cable']!r} is not in \"cables\"")
    report = {"cables": rows, "connections": m.get("connections", []), "problems": problems}
    out = pr.out / "wiring"
    out.mkdir(parents=True, exist_ok=True)
    (out / "wiring.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    md = [f"# Wiring: {m.get('name', 'model')}", ""]
    if rows:
        md += ["## Cables", "", "| Cable | From | To | Diameter | Route | Cut to | Notes |", "|---|---|---|---|---|---|---|"]
        for r in rows:
            notes = "; ".join(x for x in [f"{r['wires']} wires" if r["wires"] else "", r["note"],
                                           f"moves: {r['take_up_mm']} mm of loop to take up" if "take_up_mm" in r else "",
                                           "plus its length outside the model" if r["open_end"] else "",
                                           "ROUTE BLOCKED by " + ", ".join(b["part"] for b in r["blocked_by"]) if r["blocked_by"] else ""] if x)
            md.append(f"| {r['name']} | {r['from']} | {r['to']} | {r['d']:g} mm | {r['route_mm']:.0f} mm | **{r['cut_mm']} mm** | {notes} |")
        md += ["", "Cut length = longest route + slack + allowance for the ends, rounded up to 5 mm.", ""]
    if report["connections"]:
        md += ["## Connections", "", "| From | To | Signal | Wire | Cable |", "|---|---|---|---|---|"]
        for k in report["connections"]:
            md.append(f"| {k.get('from', '')} | {k.get('to', '')} | {k.get('signal', '')} | {k.get('wire', '')} | {k.get('cable', '')} |")
        md.append("")
    (out / "wiring.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    log(f"  wiring table: {(out / 'wiring.md').relative_to(pr.root).as_posix()}")
    return report, problems


def main():
    ap = args(__doc__.split("\n")[0])
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        export(pr, log=lambda s: None)
        _, problems = wiring(pr)
    except Exception as e:
        print(f"WIRING FAILED TO RUN\n{e}", file=sys.stderr)
        return 2
    for p in problems:
        print(f"PROBLEM: {p}")
    print("wiring ok" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
