"""Printed circuits in conductive filament: what each conductor will really do.

    python -m studio.circuits                          # check every net and load in the manifest
    python -m studio.circuits --pitch 0.3              # finer grid (slower, a little more exact)
    python -m studio.circuits --measured strip_30=820 strip_60=1510 strip_120=2900
                                                       # multimeter readings in ohms -> the filament's resistivity,
                                                       # and the contact resistance of each kind of connection

Conductive filament is a resistor, not a wire. For each net (a conductor joining some pads) this works out:
  resistance  between its pads, from the real printed shape (the conductor is cut into small cubes and solved as
              a resistor network; layers conduct worse across than along, if the filament says so)
  opens       a pad that is not on the conductor, or two pads that the conductor does not join
  shorts      two different nets (or a stray conductive part) closer than the clearance
and for each load (an LED, something drawing current): the current it will get, the voltage lost in the traces,
and the heat. Low voltage only.

Manifest (docs/MANIFEST.md):
  "filaments": {"cond": {"material": "PLA", "conductive": true, "resistivity_ohm_cm": 30, "resistivity_z_ohm_cm": 115}}
  "nets":  [{"name": "led_plus", "kind": "led", "parts": ["traces"],
             "pads": [{"name": "terminal", "at": "$term_p", "r": 3.5}, {"name": "led", "at": "$led_a"}],
             "max_ohm": 5000, "current_ma": 5, "max_drop_v": 1.0}]
  "loads": [{"name": "led", "supply_v": 5, "vf": 2.0, "series_ohm": 0, "want_ma": [1, 20],
             "through": [["led_plus", "terminal", "led"], ["led_minus", "led", "terminal"]]}]
  "circuits": {"clearance_mm": 0.8}

A net's parts may hold other nets' conductors too (one "traces" part for everything): only the piece of
conductor that a net's pads sit on belongs to that net.

Accuracy: the grid gives the shape to within about one cube; expect 10-15 %. The filament's resistivity varies far
more than that with brand and print settings: print the coupons (examples/coupons) and use --measured.
Writes out/circuits.json. Exit 1 when there are problems.
"""
import json
import sys

from .export import export
from .project import Project, args


def _libs():
    try:
        import numpy
        import scipy.sparse
        import scipy.sparse.csgraph
        import scipy.sparse.linalg
        import scipy.spatial
        import trimesh
    except ImportError as e:
        raise SystemExit(f"studio.circuits needs numpy, scipy and trimesh ({e.name} is missing): pip install -r requirements.txt")
    return numpy, scipy, trimesh


def conductive(fil):
    return bool(fil) and (fil.get("conductive") is True or "resistivity_ohm_cm" in fil)


def voxelize(np, tris, origin, shape, h):
    """Which grid cubes have their centre inside the closed mesh `tris` (m, 3, 3): a ray up every column,
    inside between an odd and an even crossing."""
    nx, ny, nz = shape
    cx = origin[0] + (np.arange(nx) + 0.5) * h + h * 3.7e-4          # nudged off any edge that lies on a grid line
    cy = origin[1] + (np.arange(ny) + 0.5) * h + h * 5.3e-4
    toggles = np.zeros((nx * ny, nz + 1), np.int32)
    for t in tris:
        (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = t
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-12:
            continue
        i0 = max(0, int(np.floor((min(x0, x1, x2) - origin[0]) / h - 0.5)))
        i1 = min(nx - 1, int(np.ceil((max(x0, x1, x2) - origin[0]) / h - 0.5)))
        j0 = max(0, int(np.floor((min(y0, y1, y2) - origin[1]) / h - 0.5)))
        j1 = min(ny - 1, int(np.ceil((max(y0, y1, y2) - origin[1]) / h - 0.5)))
        if i1 < i0 or j1 < j0:
            continue
        X, Y = np.meshgrid(cx[i0:i1 + 1], cy[j0:j1 + 1], indexing="ij")
        a = ((y1 - y2) * (X - x2) + (x2 - x1) * (Y - y2)) / den
        b = ((y2 - y0) * (X - x2) + (x0 - x2) * (Y - y2)) / den
        c = 1 - a - b
        ins = (a >= 0) & (b >= 0) & (c >= 0)
        if not ins.any():
            continue
        ii, jj = np.nonzero(ins)
        z = a[ins] * z0 + b[ins] * z1 + c[ins] * z2
        k = np.clip(np.ceil((z - origin[2]) / h - 0.5).astype(int), 0, nz)          # first cube centre above the crossing
        np.add.at(toggles, ((i0 + ii) * ny + (j0 + jj), k), 1)
    return (np.cumsum(toggles[:, :nz], axis=1) % 2 == 1).reshape(nx, ny, nz)


class Conductor:
    """All conductive parts as one grid of cubes with a resistivity each, and the network between them."""

    def __init__(self, np, scipy, meshes, rho, pitch=None):
        self.np, self.scipy = np, scipy
        lo = np.min([t.bounds[0] for t in meshes.values()], axis=0) - 1e-3
        hi = np.max([t.bounds[1] for t in meshes.values()], axis=0) + 1e-3
        size = hi - lo
        thin = min(float(min(t.extents)) for t in meshes.values())
        self.h = h = pitch or float(min(0.5, max(0.2, thin / 4), ) if np.prod(size / 0.5) < 6e6 else (np.prod(size) / 6e6) ** (1 / 3))
        self.origin = lo
        self.shape = shape = tuple(int(np.ceil(s / h)) for s in size)
        self.part = np.full(shape, -1, np.int16)                    # which part each cube belongs to
        self.names = list(meshes)
        for i, (n, t) in enumerate(meshes.items()):
            self.part[voxelize(np, np.asarray(t.triangles), lo, shape, h) & (self.part < 0)] = i
        filled = self.part >= 0
        self.node = np.full(shape, -1, np.int64)
        self.node[filled] = np.arange(int(filled.sum()))
        self.n = int(filled.sum())
        rxy = np.array([rho[n][0] for n in self.names])[self.part[filled]] * 10          # ohm.cm -> ohm.mm
        rz = np.array([rho[n][1] for n in self.names])[self.part[filled]] * 10
        rows, cols, vals = [], [], []
        for axis, r in ((0, rxy), (1, rxy), (2, rz)):
            a = [slice(None)] * 3
            b = [slice(None)] * 3
            a[axis], b[axis] = slice(0, -1), slice(1, None)
            i, j = self.node[tuple(a)].ravel(), self.node[tuple(b)].ravel()
            ok = (i >= 0) & (j >= 0)
            i, j = i[ok], j[ok]
            g = 2 * h / (r[i] + r[j])                               # two half cubes in series: conductance in siemens
            rows += [i, j]
            cols += [j, i]
            vals += [g, g]
        G = scipy.sparse.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(self.n, self.n)).tocsr()
        self.G = G
        self.L = scipy.sparse.diags(np.asarray(G.sum(axis=1)).ravel()) - G
        self.comp = scipy.sparse.csgraph.connected_components(G, directed=False)[1]
        idx = np.argwhere(filled)
        self.centres = lo + (idx + 0.5) * h
        self.tree = scipy.spatial.cKDTree(self.centres)

    def electrode(self, at, r, parts):
        """Cubes of the named parts within r of a point; (node ids, distance to the nearest conductor)."""
        np = self.np
        allowed = np.isin(self.part[self.part >= 0], [self.names.index(p) for p in parts if p in self.names])
        near = np.array(self.tree.query_ball_point(at, r), dtype=int)
        near = near[allowed[near]] if len(near) else near
        if len(near):
            return near, 0.0
        d, _ = self.tree.query(at)
        return near, float(d)

    def resistance(self, a, b):
        """Ohms between two sets of cubes (None if they are not joined)."""
        np, scipy = self.np, self.scipy
        if self.comp[a[0]] != self.comp[b[0]]:
            return None
        if np.intersect1d(a, b).size:
            return 0.0
        inside = np.flatnonzero(self.comp == self.comp[a[0]])
        fixed = np.zeros(self.n, bool)
        fixed[a] = fixed[b] = True
        v = np.zeros(self.n)
        v[a] = 1.0
        free = inside[~fixed[inside]]
        if len(free):
            A = self.L[free][:, free].tocsc()
            rhs = self.G[free][:, a].sum(axis=1).A1
            if len(free) < 80000:
                v[free] = scipy.sparse.linalg.spsolve(A, rhs)
            else:
                M = scipy.sparse.diags(1.0 / A.diagonal())
                v[free], info = scipy.sparse.linalg.cg(A, rhs, M=M, rtol=1e-8, maxiter=20000)
                if info:
                    raise RuntimeError("the resistance solve did not settle: try a coarser --pitch")
        current = float((self.G[a] @ (1.0 - v)).sum())              # amps out of electrode a at one volt
        return 1.0 / current if current > 1e-15 else None


def analyse(pr, pitch=None, log=print):
    np, scipy, trimesh = _libs()
    m = pr.resolved()
    fils = m.get("filaments", {})
    by = {p["name"]: p for p in m["parts"]}
    cond = {n: fils[p["filament"]] for n, p in by.items() if conductive(fils.get(p.get("filament")))}
    nets, loads = m.get("nets", []), m.get("loads", [])
    problems, notes, rows = [], [], []
    for net in nets:
        for n in net["parts"]:
            if n not in cond:
                problems.append(f"net {net['name']}: part {n} is not printed in a conductive filament "
                                '(give its filament "conductive": true and a "resistivity_ohm_cm")')
    if not cond:
        return {"nets": [], "loads": [], "notes": ["no part is printed in a conductive filament"], "problems": problems}, None
    guessed = sorted({by[n]["filament"] for n, f in cond.items() if "resistivity_ohm_cm" not in f})
    if guessed:
        notes.append(f"no resistivity_ohm_cm for filament {', '.join(guessed)}: 30 ohm.cm assumed (a typical carbon PLA). "
                     "Print the coupons and measure.")
    rho = {n: (float(f.get("resistivity_ohm_cm", 30)), float(f.get("resistivity_z_ohm_cm", f.get("resistivity_ohm_cm", 30)))) for n, f in cond.items()}
    meshes = {n: trimesh.load_mesh(pr.view / f"{n}.stl", process=True) for n in cond}
    c = Conductor(np, scipy, meshes, rho, pitch)
    log(f"  {len(cond)} conductive part(s), {c.n} cubes of {c.h:.2f} mm")
    owner = {}                                   # piece of conductor (connected component) -> net that claims it
    R = {}                                       # (net, pad a, pad b) -> ohms
    electrodes = {}
    shorted = set()
    for net in nets:
        parts = [n for n in net["parts"] if n in cond]
        pads = []
        for pad in net.get("pads", []):
            e, d = c.electrode(np.array(pad["at"], float), pad.get("r", 1.5), parts)
            if not len(e):
                problems.append(f"net {net['name']}: pad {pad['name']} at {pad['at']} is not on the conductor "
                                f"(nearest conductor is {d:.1f} mm away)")
                continue
            electrodes[(net["name"], pad["name"])] = e
            pads.append(pad["name"])
            other = owner.setdefault(int(c.comp[e[0]]), net["name"])
            if other != net["name"] and (other, net["name"]) not in shorted:
                shorted.add((other, net["name"]))
                problems.append(f"SHORT: nets {other} and {net['name']} are one piece of conductor: they touch, or the gap between them "
                                f"is under the grid size ({c.h:.2f} mm), which is too thin to insulate anyway")
        row = {"net": net["name"], "kind": net.get("kind", "signal"), "pads": pads, "ohms": {}}
        for b in pads[1:]:
            r = c.resistance(electrodes[(net["name"], pads[0])], electrodes[(net["name"], b)])
            if r is None:
                problems.append(f"OPEN: net {net['name']}: pads {pads[0]} and {b} are not joined by the conductor")
                continue
            R[(net["name"], pads[0], b)] = R[(net["name"], b, pads[0])] = r
            row["ohms"][f"{pads[0]}-{b}"] = round(r, 1)
            if "max_ohm" in net and r > net["max_ohm"]:
                problems.append(f"net {net['name']}: {r:.0f} ohm from {pads[0]} to {b}, more than the {net['max_ohm']:g} ohm allowed")
            if "current_ma" in net:
                drop = r * net["current_ma"] / 1000
                row.setdefault("drop_v", {})[f"{pads[0]}-{b}"] = round(drop, 2)
                row.setdefault("heat_mw", {})[f"{pads[0]}-{b}"] = round(drop * net["current_ma"], 1)
                if "max_drop_v" in net and drop > net["max_drop_v"]:
                    problems.append(f"net {net['name']}: loses {drop:.2f} V at {net['current_ma']:g} mA from {pads[0]} to {b} "
                                    f"(allowed {net['max_drop_v']:g} V): make it shorter and fatter, or use real wire in a wire_channel")
        rows.append(row)
    # stray conductor, and nets too close together
    clearance = (m.get("circuits") or {}).get("clearance_mm", 0.8)
    comps = np.unique(c.comp)
    claimed = set(owner)
    big = [k for k in comps if (c.comp == k).sum() * c.h ** 3 > 2.0]
    stray = [k for k in big if k not in claimed]
    if stray and nets:
        notes.append(f"{len(stray)} piece(s) of conductor belong to no net (no pad on them): they do nothing, or are a missing pad")
    label = {k: owner.get(k, f"stray conductor near {np.round(c.centres[c.comp == k].mean(axis=0), 1).tolist()}") for k in big}
    # gaps are measured on the real surfaces (points about 0.2 mm apart), not on the grid
    clouds = {}
    for n, t in meshes.items():
        for body in t.split(only_watertight=False):
            if body.area < 4:
                continue
            pts = np.vstack([np.asarray(body.vertices), trimesh.sample.sample_surface(body, int(min(60000, max(200, body.area / 0.04))), seed=0)[0]])
            near = c.comp[c.tree.query(pts[:: max(1, len(pts) // 40)])[1]]
            k = int(np.bincount(near).argmax())                     # the piece of conductor this body is
            clouds.setdefault(k, []).append(pts)
    clouds = {k: np.vstack(v) for k, v in clouds.items() if k in big}
    keys = sorted(clouds)
    for i, a in enumerate(keys):
        ta = scipy.spatial.cKDTree(clouds[a])
        for b in keys[i + 1:]:
            if a not in claimed and b not in claimed:
                continue
            d, _ = ta.query(clouds[b], distance_upper_bound=clearance + 0.5)
            gap = float(d.min())
            if np.isfinite(gap) and gap - 0.05 < clearance:
                problems.append(f"NEAR SHORT: {label[a]} and {label[b]} come within about {gap:.1f} mm "
                                f"(clearance {clearance:g} mm): plain plastic that thin may not insulate")
    out_loads = []
    for ld in loads:
        total, missing = ld.get("series_ohm", 0.0), False
        for net, a, b in ld["through"]:
            if (net, a, b) not in R and (net, a) in electrodes and (net, b) in electrodes:
                r = c.resistance(electrodes[(net, a)], electrodes[(net, b)])
                if r is not None:
                    R[(net, a, b)] = r
            if (net, a, b) not in R:
                missing = True
                problems.append(f"load {ld['name']}: no path through net {net} from {a} to {b}")
            else:
                total += R[(net, a, b)]
        if missing:
            continue
        volts = ld.get("supply_v", 5.0) - ld.get("vf", 0.0)
        ma = max(0.0, volts / total * 1000) if total > 0 else float("inf")
        traces = total - ld.get("series_ohm", 0.0)
        row = {"load": ld["name"], "ohms_total": round(total, 1), "ohms_in_traces": round(traces, 1), "current_ma": round(ma, 2),
               "lost_in_traces_v": round(traces * ma / 1000, 2), "heat_in_traces_mw": round(traces * (ma / 1000) ** 2 * 1000, 1)}
        out_loads.append(row)
        lo, hi = ld.get("want_ma", [None, None])
        if lo is not None and ma < lo:
            need = volts / (lo / 1000)
            problems.append(f"load {ld['name']}: only {ma:.2f} mA (wants {lo:g} or more). The traces are {traces:.0f} ohm; "
                            f"{need:.0f} ohm in total would give {lo:g} mA: shorter and fatter traces, a higher supply voltage, or real wire")
        if hi is not None and ma > hi:
            problems.append(f"load {ld['name']}: {ma:.1f} mA, more than {hi:g}: add a series resistor of about "
                            f"{volts / (hi / 1000) - total:.0f} ohm (\"series_ohm\") or lengthen a trace")
        if row["heat_in_traces_mw"] > 150:
            notes.append(f"load {ld['name']}: {row['heat_in_traces_mw']:g} mW turns to heat in the traces: thin plastic will warm up")
    report = {"pitch_mm": round(c.h, 3), "nets": rows, "loads": out_loads, "notes": notes, "problems": problems}
    return report, (c, electrodes, R)


def fit_measured(pr, measured, state, report):
    """Multimeter readings against the model: resistivity from nets marked "fit", contact resistance from the rest."""
    np, scipy, trimesh = _libs()
    m = pr.resolved()
    c, electrodes, R = state
    nets = {n["name"]: n for n in m.get("nets", [])}
    lines, groups, rest = [], {}, []
    for name, ohms in measured.items():
        if name not in nets:
            raise ValueError(f"--measured: no net called {name} (nets: {', '.join(nets)})")
        pads = [p["name"] for p in nets[name].get("pads", [])]
        key = (name, pads[0], pads[1]) if len(pads) >= 2 else None
        if key not in R:
            raise ValueError(f"--measured: net {name} has no resistance between its first two pads")
        part = by_part(m, nets[name])
        rho = float(part.get("resistivity_z_ohm_cm" if nets[name].get("fit") == "z" else "resistivity_ohm_cm", part.get("resistivity_ohm_cm", 30)))
        k = R[key] / rho                                           # ohm per ohm.cm: the shape alone
        if nets[name].get("fit"):
            groups.setdefault(nets[name]["fit"], []).append((name, k, ohms))
        else:
            rest.append((name, R[key], ohms))
    for g, rows in groups.items():
        field = "resistivity_z_ohm_cm" if g == "z" else "resistivity_ohm_cm"
        ks, rs = np.array([r[1] for r in rows]), np.array([r[2] for r in rows])
        if len(rows) >= 2 and np.ptp(ks) > 1e-9:
            slope, intercept = np.polyfit(ks, rs, 1)               # R = rho * K + (contact at both ends)
            lines.append(f'{g}: "{field}": {slope:.1f}   (from {len(rows)} lengths; {intercept:.0f} ohm of each reading was the contacts, about {intercept / 2:.0f} ohm per end)')
            if intercept < 0:
                lines.append("    the contact figure came out negative: the readings don't lie on a line, measure again")
        else:
            lines.append(f'{g}: "{field}": {rs[0] / ks[0]:.1f}   (one length only: this still includes the contacts, so it is an upper limit)')
    for name, calc, ohms in rest:
        lines.append(f"{name}: measured {ohms:g} ohm, the conductor alone is {calc:.0f} ohm -> about {(ohms - calc) / 2:.0f} ohm per connection"
                     + (" (less than the conductor: check the filament's resistivity first)" if ohms < calc else ""))
    return lines


def by_part(m, net):
    part = next(p for p in m["parts"] if p["name"] == net["parts"][0])
    return m.get("filaments", {}).get(part.get("filament"), {})


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("--pitch", type=float, help="grid size in mm (default: chosen from the thinnest conductor, 0.2 to 0.5)")
    ap.add_argument("--measured", nargs="+", metavar="NET=OHMS", help="multimeter readings between each net's first two pads")
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        export(pr, log=lambda s: None)
        report, state = analyse(pr, a.pitch)
        fitted = []
        if a.measured:
            if state is None:
                raise ValueError("--measured: there is no conductive part to compare with")
            fitted = fit_measured(pr, {k: float(v) for k, _, v in (s.partition("=") for s in a.measured)}, state, report)
            report["measured"] = fitted
    except Exception as e:
        print(f"CIRCUITS FAILED TO RUN\n{e}", file=sys.stderr)
        return 2
    (pr.out / "circuits.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    for r in report["nets"]:
        ohms = ", ".join(f"{k}: {v:g} ohm" + (f" ({r['drop_v'][k]:g} V lost, {r['heat_mw'][k]:g} mW)" if "drop_v" in r and k in r["drop_v"] else "")
                         for k, v in r["ohms"].items())
        print(f"  net {r['net']} ({r['kind']}): {ohms or 'one pad' if r['pads'] else 'no pad on the conductor'}")
    for r in report["loads"]:
        print(f"  load {r['load']}: {r['current_ma']:g} mA through {r['ohms_total']:g} ohm ({r['lost_in_traces_v']:g} V and {r['heat_in_traces_mw']:g} mW lost in the traces)")
    for n in report["notes"]:
        print(f"  note: {n}")
    for line in fitted:
        print(f"  measured: {line}")
    for p in report["problems"]:
        print(f"PROBLEM: {p}")
    if not a.measured:
        print("circuits ok" if not report["problems"] else f"{len(report['problems'])} problem(s)")
    return 1 if report["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
