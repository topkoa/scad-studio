"""Find how far each joint can really move before parts collide.

    python -m studio.limits [--project DIR] [--beyond 30] [--steps 48] [--joint ID]

Each free joint is swept from its rest value toward both ends, the others staying at rest, and the first
contact is narrowed down to 1/16 of a sweep step. With --beyond N the sweep carries on N units (degrees or mm)
past the declared min and max, to show where the hard stops really are and how much margin the declared range
leaves. Where an actuator drives the joint through a straight-line map, the matching actuator range is given
too. Nothing is changed: put the numbers you want into "joints" (and the actuator's "range") yourself.

Writes out/limits.json. Exit 1 when a declared range is not clear.
"""
import json
import sys

from .check import _libs, allowed_pairs, clashes, load
from .export import export
from .project import Project, args


def _coupled(m, joints):
    for c in m.get("coupled", []):
        joints[c["joint"]] = joints[c["from"]] * c.get("ratio", 1) + c.get("offset", 0)
    return joints


def _to_actuator(a, value):
    """Actuator value that gives this joint value, through a straight-line map; None if there is no such map."""
    table = (a.get("map") or {}).get("linear") if isinstance(a.get("map"), dict) else None
    if not table:
        return None
    pts = sorted(table, key=lambda p: p[1])
    for (a0, j0), (a1, j1) in zip(pts, pts[1:]):
        if j0 <= value <= j1 and j1 != j0:
            return a0 + (a1 - a0) * (value - j0) / (j1 - j0)
    return None


def limits(pr, beyond=0.0, steps=48, only=None, log=print):
    np, trimesh, manifold3d = _libs()
    m = pr.resolved()
    _, solids = load(pr, m)
    limit = (m.get("check") or {}).get("overlap_mm3", 0.5)
    allowed = allowed_pairs(m)
    jdefs = m.get("joints", {})
    rest = {k: d.get("rest", d["min"]) for k, d in jdefs.items()}
    followers = {c["joint"] for c in m.get("coupled", [])}
    rows, problems = [], []

    def hit(jid, v):
        found = clashes(np, m, solids, _coupled(m, {**rest, jid: v}), allowed, limit)
        return max(found, key=lambda f: f[2])[:3] if found else None

    for jid, d in jdefs.items():
        if jid in followers or d.get("driven") or (only and jid != only):
            continue
        lo, hi, r = d["min"], d["max"], rest[jid]
        unit = d.get("unit", "")
        row = {"joint": jid, "declared": [lo, hi], "rest": r, "unit": unit}
        if hit(jid, r):
            a, b, v = hit(jid, r)
            problems.append(f"{jid}: parts already overlap at rest ({a} and {b}, {v:.1f} mm^3): fix that first (python -m studio.check)")
            rows.append({**row, "clear": None})
            continue
        step = (hi - lo) / steps if hi > lo else 1.0
        ends = []
        for sign, end in ((-1, lo - beyond), (1, hi + beyond)):
            good, stop = r, None
            v = r
            while (end - v) * sign > 1e-9:
                v = v + sign * min(step, abs(end - v))
                h = hit(jid, v)
                if h:
                    bad = v
                    for _ in range(4):                          # narrow the first contact down
                        mid = (good + bad) / 2
                        h2 = hit(jid, mid)
                        if h2:
                            bad, h = mid, h2
                        else:
                            good = mid
                    stop = {"at": round(bad, 2), "a": h[0], "b": h[1], "mm3": round(h[2], 2)}
                    break
                good = v
            ends.append((good, stop))
        (cmin, smin), (cmax, smax) = ends
        ok = cmin <= lo + 1e-6 and cmax >= hi - 1e-6            # judged before rounding: a limit need not be a round number
        cmin, cmax = round(cmin, 2), round(cmax, 2)
        row.update(clear=[cmin, cmax], stop_min=smin, stop_max=smax)
        text = f"{jid}: declared {lo:g} to {hi:g}{unit and ' ' + unit}, clear {cmin:g} to {cmax:g}"
        for name, s, declared in (("low", smin, lo), ("high", smax, hi)):
            if s:
                inside = (s["at"] - declared) * (1 if name == "high" else -1) < -1e-6
                text += f"; {name} stop at {s['at']:g} ({s['a']} meets {s['b']}" + \
                        (")" if inside else f", {abs(s['at'] - declared):g} past the declared end)")
            elif beyond:
                text += f"; nothing in the way up to {beyond:g} past the {name} end"
        for a in m.get("actuators", []):
            if a.get("drives") == jid:
                av = [_to_actuator(a, max(cmin, lo)), _to_actuator(a, min(cmax, hi))]
                if None not in av:
                    row["actuator"] = {"id": a["id"], "range": [round(x, 1) for x in sorted(av)], "declared": a["range"]}
                    text += f"; actuator {a['id']}: {min(av):.1f} to {max(av):.1f} (declared {a['range'][0]:g} to {a['range'][1]:g})"
        log(("  " if ok else "  NOT CLEAR  ") + text)
        if not ok:
            problems.append(f"{jid}: the declared range {lo:g} to {hi:g} is not clear: parts collide outside {cmin:g} to {cmax:g}")
        rows.append(row)
    if not rows:
        log("  no free joints to sweep")
    (pr.out / "limits.json").write_text(json.dumps({"beyond": beyond, "joints": rows, "problems": problems}, indent=1), encoding="utf-8")
    return rows, problems


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("--beyond", type=float, default=0, help="also sweep this far past the declared ends (degrees or mm)")
    ap.add_argument("--steps", type=int, default=48, help="sweep steps across the declared range (default 48)")
    ap.add_argument("--joint", help="only this joint")
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        export(pr, log=lambda s: None)
        _, problems = limits(pr, a.beyond, max(a.steps, 2), a.joint)
    except Exception as e:
        print(f"LIMITS FAILED TO RUN\n{e}", file=sys.stderr)
        return 2
    for p in problems:
        print(f"PROBLEM: {p}")
    print("every declared range is clear" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
