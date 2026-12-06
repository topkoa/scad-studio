"""Make bed-ready print files: each printed part turned the best way up and set on the bed.

    python -m studio.print_prep [part ...] [--project DIR]

-> out/print/<part>.stl and out/print/report.json (which way up, size, volume, weight if solid, overhang area).

Which way up: the six axis directions are tried and the one with the least overhang that needs support wins
(then the lowest). Fix it yourself with "print": {"up": [x, y, z]} on the part (a direction in model
coordinates that should point up on the bed). Other "print" fields: "qty", "mirror": true (also writes
<part>_mirrored.stl), "material". Parts with "kind": "bought" or "print": false are skipped.

Each file holds only the part.
"""
import json
import sys

from .export import export
from .project import Project, args

OVERHANG = 0.707          # faces pointing more than 45 degrees downward need support
DENSITY = {"PLA": 1.24, "PETG": 1.27, "ABS": 1.04, "ASA": 1.07, "TPU": 1.21}
UPS = [(0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)]


def _turn(np, trimesh, mesh, up):
    up = np.array(up, float)
    t = mesh.copy()
    t.apply_transform(trimesh.geometry.align_vectors(up / np.linalg.norm(up), [0, 0, 1]))
    return t


def _support_area(np, t):
    """Area (mm^2) of downward faces that are not resting on the bed."""
    z0 = t.bounds[0][2]
    down = t.face_normals[:, 2] < -OVERHANG
    off_bed = t.triangles_center[:, 2] > z0 + 0.3
    return float(t.area_faces[down & off_bed].sum())


def prep(pr, only=None, log=print):
    try:
        import numpy as np
        import trimesh
    except ImportError as e:
        raise SystemExit(f"studio.print_prep needs numpy and trimesh ({e.name} is missing): pip install -r requirements.txt")
    m = pr.resolved()
    bed = m.get("bed", [220, 220, 250])
    out = pr.out / "print"
    out.mkdir(parents=True, exist_ok=True)
    report, problems = {}, []
    for p in m["parts"]:
        n, spec = p["name"], p.get("print") if isinstance(p.get("print"), dict) else {}
        if p.get("kind") == "bought" or p.get("print") is False or (only and n not in only):
            continue
        mesh = trimesh.load_mesh(pr.view / f"{n}.stl", process=True)
        if spec.get("up"):
            best_up, best = tuple(spec["up"]), _turn(np, trimesh, mesh, spec["up"])
        else:
            scored = []
            for up in UPS:
                t = _turn(np, trimesh, mesh, up)
                scored.append((round(_support_area(np, t), 1), round(float(t.extents[2]), 2), up, t))
            scored.sort(key=lambda s: s[:2])
            best_up, best = scored[0][2], scored[0][3]
        lo, hi = best.bounds
        best.apply_translation([bed[0] / 2 - (lo[0] + hi[0]) / 2, bed[1] / 2 - (lo[1] + hi[1]) / 2, -lo[2]])
        size = [round(float(v), 2) for v in best.extents]
        fits = all(a <= b for a, b in zip(sorted(size[:2]), sorted(bed[:2]))) and size[2] <= bed[2]
        if not fits:
            problems.append(f"{n}: {size} mm does not fit the bed {bed} this way up")
        best.export(out / f"{n}.stl")
        files = [f"{n}.stl"]
        if spec.get("mirror"):
            mir = best.copy()
            mir.apply_transform(np.diag([-1, 1, 1, 1]))
            mir.invert()
            mir.apply_translation([bed[0], 0, 0])
            mir.export(out / f"{n}_mirrored.stl")
            files.append(f"{n}_mirrored.stl")
        material = spec.get("material", "PLA")
        vol = float(abs(best.volume)) / 1000
        report[n] = {"files": files, "qty": spec.get("qty", 1), "material": material, "up_in_model": list(best_up),
                     "size_mm": size, "fits_bed": fits, "volume_cm3": round(vol, 2),
                     "solid_weight_g": round(vol * DENSITY.get(material, 1.24), 1),
                     "overhang_needing_support_mm2": round(_support_area(np, best), 1)}
        r = report[n]
        log(f"  {n}: up {r['up_in_model']}, {size} mm, {r['volume_cm3']} cm^3, overhang {r['overhang_needing_support_mm2']} mm^2"
            + (f", x{r['qty']}" if r["qty"] != 1 else ""))
    (out / "report.json").write_text(json.dumps({"bed": bed, "parts": report, "problems": problems}, indent=1), encoding="utf-8")
    return report, problems


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("parts", nargs="*", help="parts to prepare (default: all printed parts)")
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        export(pr, log=lambda s: None)
        names = {p["name"] for p in pr.resolved()["parts"]}
        unknown = [p for p in a.parts if p not in names]
        if unknown:
            raise ValueError(f"unknown part(s): {', '.join(unknown)}")
        report, problems = prep(pr, set(a.parts) or None)
    except Exception as e:
        print(f"PRINT PREP FAILED\n{e}", file=sys.stderr)
        return 2
    for p in problems:
        print(f"PROBLEM: {p}")
    print(f"{len(report)} print file(s) in out/print/")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
