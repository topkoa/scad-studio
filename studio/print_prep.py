"""Make bed-ready print files: each printed object turned the best way up and set on the bed, with a
filament plan saying which file is printed in which filament.

    python -m studio.print_prep [part ...] [--project DIR]

-> out/print/<part>.stl                one file per printed part
   out/print/report.json               which way up, size, volume, weight if solid, overhang area, filament
   out/print/filaments.md              the filament plan to follow in the slicer (when the manifest has filaments)

Which way up: the six axis directions are tried and the one with the least overhang that needs support wins
(then the lowest). For an object in several filaments, height over which filaments alternate counts against
an orientation too, since every such layer costs a change and a purge. Fix it yourself with "print": {"up": [x, y, z]} on the part (a direction in model
coordinates that should point up on the bed). Other "print" fields: "qty", "mirror": true (also writes
<part>_mirrored.stl), "material". Parts with "kind": "bought" or "print": false are skipped.

Filaments: the manifest's "filaments" table names the spools; a part's "filament" picks one. A part with
"print_with": "<main part>" is printed fused into that part as one multi-filament object (an inlay, lettering,
a soft pad): both files are turned and placed together, so loaded together in a slicer they line up.
Nothing here is specific to a printer or slicer: the output is plain STL plus a plan.

Print settings: a part that must be printed a particular way says so with "print": {"settings": "strong"},
naming an entry of the manifest's "print_settings" table, e.g.
"print_settings": {"strong": {"label": "Strong", "walls": 4, "infill": "40 %", "notes": "takes the load"}}.
The keys are yours (they are written out as given, for whatever slicer is used). out/print/settings.md lists
which objects need which settings, and studio.plates keeps different settings on different plates.

Each file holds only the part.
"""
import json
import sys

from . import filaments as F
from .export import export
from .project import Project, args

OVERHANG = 0.707          # faces pointing more than 45 degrees downward need support
CHANGE_COST = 100       # one mm of height with filament changes is counted like this many mm^2 of overhang
UPS = [(0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)]


def _support_area(t):
    """Area (mm^2) of downward faces that are not resting on the bed."""
    z0 = t.bounds[0][2]
    down = t.face_normals[:, 2] < -OVERHANG
    off_bed = t.triangles_center[:, 2] > z0 + 0.3
    return float(t.area_faces[down & off_bed].sum())


def _fuse(np, trimesh, meshes):
    """The object's outer shape. Parts printed into each other are joined, so the face where an inlay sits in its
    pocket is inside the object and is not mistaken for an overhang."""
    if len(meshes) == 1:
        return meshes[0]
    try:
        import manifold3d
        solid = None
        for t in meshes:
            s = manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(t.vertices, np.float32),
                                                    tri_verts=np.asarray(t.faces, np.uint32)))
            solid = s if solid is None else solid + s
        out = solid.to_mesh()
        fused = trimesh.Trimesh(vertices=np.asarray(out.vert_properties)[:, :3], faces=np.asarray(out.tri_verts), process=True)
        if len(fused.faces):
            return fused
    except Exception:
        pass
    return trimesh.util.concatenate(meshes)          # without manifold3d: overhang is overestimated at the joins


def _change_height(np, meshes, turn):
    """Height (mm) of the layers in which a second filament is laid down: each of those layers costs a filament
    change and a purge, so for a multi-filament object a low number matters more than anything else."""
    spans = []
    for t in meshes[1:]:
        z = (np.asarray(t.vertices) @ turn[:3, :3].T)[:, 2]
        spans.append((float(z.min()), float(z.max())))
    total, end = 0.0, None
    for lo, hi in sorted(spans):
        if end is None or lo > end:
            total, end = total + hi - lo, hi
        elif hi > end:
            total, end = total + hi - end, hi
    return round(total, 1)


def groups(m):
    """[(main part, [parts printed with it])] for everything that gets printed, in manifest order."""
    printed = [p for p in m["parts"] if p.get("kind") != "bought" and p.get("print") is not False]
    return [(p, [q for q in printed if q.get("print_with") == p["name"]]) for p in printed if "print_with" not in p]


def prep(pr, only=None, log=print):
    try:
        import numpy as np
        import trimesh
    except ImportError as e:
        raise SystemExit(f"studio.print_prep needs numpy and trimesh ({e.name} is missing): pip install -r requirements.txt")
    m = pr.resolved()
    bed = m.get("bed", [220, 220, 250])
    filaments = m.get("filaments", {})
    out = pr.out / "print"
    out.mkdir(parents=True, exist_ok=True)
    report, problems, objects = {}, [], []
    for main, extra in groups(m):
        members = [main] + extra
        if only and not any(p["name"] in only for p in members):
            continue
        spec = main.get("print") if isinstance(main.get("print"), dict) else {}
        meshes = [trimesh.load_mesh(pr.view / f"{p['name']}.stl", process=True) for p in members]
        whole = _fuse(np, trimesh, meshes)

        def turn(up):
            up = np.array(up, float)
            return trimesh.geometry.align_vectors(up / np.linalg.norm(up), [0, 0, 1])

        if spec.get("up"):
            best_up = tuple(spec["up"])
        else:
            scored = []
            for up in UPS:
                t = whole.copy()
                t.apply_transform(turn(up))
                cost = _support_area(t) + CHANGE_COST * _change_height(np, meshes, turn(up))
                scored.append((round(cost, 1), round(float(t.extents[2]), 2), up))
            best_up = min(scored)[2]
        move = turn(best_up)
        placed = whole.copy()
        placed.apply_transform(move)
        lo, hi = placed.bounds
        shift = trimesh.transformations.translation_matrix(
            [bed[0] / 2 - (lo[0] + hi[0]) / 2, bed[1] / 2 - (lo[1] + hi[1]) / 2, -lo[2]])
        move = shift @ move                              # one transform for every part of the object: they stay lined up
        placed.apply_transform(shift)
        size = [round(float(v), 2) for v in placed.extents]
        fits = all(a <= b for a, b in zip(sorted(size[:2]), sorted(bed[:2]))) and size[2] <= bed[2]
        if not fits:
            problems.append(f"{main['name']}: {size} mm does not fit the bed {bed} this way up")
        overhang = round(_support_area(placed), 1)
        qty = spec.get("qty", 1)
        sid = spec.get("settings")
        if sid and sid not in m.get("print_settings", {}):
            problems.append(f"{main['name']}: print settings {sid!r} are not in \"print_settings\"")
        obj = {"object": main["name"], "qty": qty, "settings": sid, "up_in_model": list(best_up), "size_mm": size, "fits_bed": fits,
               "overhang_needing_support_mm2": overhang, "files": [], "advice": [],
               "filament_change_height_mm": _change_height(np, meshes, turn(best_up)) if extra else 0}
        for p in extra:                                  # two materials fused in one object: will they hold?
            fa, fb = filaments.get(main.get("filament")), filaments.get(p.get("filament"))
            if fa and fb and fa is not fb:
                rating, advice = F.bond(fa, fb)
                if advice:
                    obj["advice"].append(f"{p['name']} ({F.material(fb)}) on {main['name']} ({F.material(fa)}): {advice}")
        for p, mesh in zip(members, meshes):
            n = p["name"]
            t = mesh.copy()
            t.apply_transform(move)
            t.export(out / f"{n}.stl")
            files = [f"{n}.stl"]
            if spec.get("mirror"):
                mir = t.copy()
                mir.apply_transform(np.diag([-1, 1, 1, 1]))
                mir.invert()
                mir.apply_translation([bed[0], 0, 0])
                mir.export(out / f"{n}_mirrored.stl")
                files.append(f"{n}_mirrored.stl")
            fid = p.get("filament")
            fil = filaments.get(fid, {})
            pspec = p.get("print") if isinstance(p.get("print"), dict) else {}
            material = fil.get("material") or pspec.get("material") or spec.get("material") or "PLA"
            dens = F.density(fil if fil else {"material": material})
            vol = float(abs(t.volume)) / 1000
            report[n] = {"files": files, "qty": qty, "filament": fid, "material": material,
                         "printed_with": main["name"] if p is not main else None,
                         "up_in_model": list(best_up), "size_mm": [round(float(v), 2) for v in t.extents],
                         "fits_bed": fits, "volume_cm3": round(vol, 2), "solid_weight_g": round(vol * dens, 1), "flexible": F.flexible(fil),
                         "overhang_needing_support_mm2": overhang if p is main else None}
            obj["files"].append({"file": files[0], "part": n, "filament": fid})
            log(f"  {n}: up {list(best_up)}, {report[n]['size_mm']} mm, {report[n]['volume_cm3']} cm^3"
                + (f", filament {fid}" if fid else "") + (f", printed with {main['name']}" if p is not main else f", overhang {overhang} mm^2")
                + (f", x{qty}" if qty != 1 else ""))
        obj["filaments"] = sorted({f["filament"] for f in obj["files"] if f["filament"]})
        objects.append(obj)
    usage = {}
    for n, r in report.items():
        if r["filament"]:
            u = usage.setdefault(r["filament"], {**filaments[r["filament"]], "parts": [], "volume_cm3": 0, "solid_weight_g": 0})
            u["parts"].append(n)
            u["volume_cm3"] = round(u["volume_cm3"] + r["volume_cm3"] * r["qty"], 2)
            u["solid_weight_g"] = round(u["solid_weight_g"] + r["solid_weight_g"] * r["qty"], 1)
    unassigned = [n for n, r in report.items() if filaments and not r["filament"]]
    if unassigned:
        problems.append(f"no filament chosen for: {', '.join(unassigned)}")
    (out / "report.json").write_text(json.dumps({"bed": bed, "parts": report, "objects": objects, "filaments": usage,
                                                 "problems": problems}, indent=1), encoding="utf-8")
    classes = m.get("print_settings", {})
    sheet = out / "settings.md"
    if classes:
        L = [f"# Print settings: {m.get('name', 'model')}", "",
             "Objects not listed under a heading print with your usual settings.", ""]
        for sid, c in classes.items():
            who = [o["object"] for o in objects if o.get("settings") == sid]
            L += [f"## {c.get('label', sid)}", ""] + [f"- {k}: {v}" for k, v in c.items() if k != "label"]
            L += ["", "Objects: " + (", ".join(f"`{n}.stl`" for n in who) or "none"), ""]
        plain = [o["object"] for o in objects if not o.get("settings")]
        if plain:
            L += ["## Usual settings", "", "Objects: " + ", ".join(f"`{n}.stl`" for n in plain), ""]
        sheet.write_text("\n".join(L), encoding="utf-8")
    elif sheet.exists():
        sheet.unlink()
    plan = out / "filaments.md"
    if filaments:
        plan.write_text(_plan(m, objects, usage, report), encoding="utf-8")
    elif plan.exists():
        plan.unlink()
    return report, problems


def _plan(m, objects, usage, report):
    """The filament plan as a page to follow in any slicer."""
    def name(fid):
        f = usage.get(fid) or m["filaments"].get(fid, {})
        return f.get("label", fid)
    lines = [f"# Filament plan: {m.get('name', 'model')}", "",
             "Weights are for solid parts: real use is lower (infill) plus whatever the printer purges on filament changes.", "",
             "## Filaments", "", "| Slot | Filament | Material | Colour | Parts | Solid weight | Notes |", "|---|---|---|---|---|---|---|"]
    known = {"label", "material", "color", "slot", "notes", "parts", "volume_cm3", "solid_weight_g", "density", "flexible"}
    for fid, u in sorted(usage.items(), key=lambda kv: (kv[1].get("slot", 99), kv[0])):
        notes = [f"{k}: {v}" for k, v in u.items() if k not in known] + [n for n in (F.hint(u), u.get("notes")) if n]
        lines.append(f"| {u.get('slot', '-')} | {u.get('label', fid)} | {u.get('material', '-')} | {u.get('color', '-')} | "
                     f"{', '.join(u['parts'])} | {u['solid_weight_g']} g | {'; '.join(notes) or '-'} |")
    lines += ["", "## Objects", ""]
    for o in objects:
        multi = len(o["files"]) > 1
        lines.append(f"### {o['object']}" + (f" (x{o['qty']})" if o["qty"] != 1 else "")
                     + (f": one object, {len(o['filaments'])} filaments" if multi else ""))
        lines.append("")
        if multi:
            lines.append("Load these files **together as one object made of several parts** (most slicers ask when you open "
                         "them in one go). They are already lined up; don't move them separately. Then give each part its filament:")
            lines.append("")
        for f in o["files"]:
            extra = report[f["part"]]["files"][1:]
            lines.append(f"- `{f['file']}`" + (f" (and `{extra[0]}`)" if extra else "") + f": {name(f['filament']) if f['filament'] else 'no filament chosen'}")
        if multi:
            lines += ["", f"Filament changes happen over {o['filament_change_height_mm']} mm of height this way up."]
        for a in o["advice"]:
            lines += ["", f"Note: {a}"]
        lines.append("")
    return "\n".join(lines)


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
    print(f"{len(report)} print file(s) in out/print/" + (", filament plan in out/print/filaments.md" if (pr.out / "print" / "filaments.md").exists() else ""))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
