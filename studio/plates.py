"""Pack the print files onto plates: one plate = one print job.

    python -m studio.plates                    # one filament set per plate (any printer)
    python -m studio.plates --mix --slots 4    # multi-filament printer: objects in different filaments share a plate
    python -m studio.plates --gap 8 --margin 10

-> out/print/plates/plate-1/plate-1.3mf       the whole plate in one file: every piece in place, its parts grouped,
                                              each part carrying its filament as a named, coloured material
   out/print/plates/plate-1/<filament>.stl    the same plate as one STL per filament, in place
   out/print/plates/plates.md                 the plan: what is on each plate, in which filament
   out/print/plates/plates.svg                a drawing of the plates
   out/print/plates/plates.json               the same as data

It runs studio.print_prep first, so every object is already turned the best way up; quantities ("print":
{"qty": n}) and mirrored copies are laid out as separate pieces. Pieces are kept `--gap` mm apart and
`--margin` mm from the bed edge, and may be turned a quarter turn to fit.

Which pieces share a plate:
  default   only objects that use exactly the same filaments (a plate never needs a spool an object on it
            does not use; works on a single-filament printer for single-filament objects)
  --mix     anything, as long as the plate needs no more than --slots different filaments

To use a plate, either open its .3mf (plain 3MF, nothing slicer-specific: the pieces arrive in place with their
parts grouped and coloured; check that each part got the filament its material names, since slicers differ in
how much of that they take over), or open all its STL files at once and, when the slicer asks, load them as ONE
object made of several parts, then give each part (file) its filament. A plate with one STL is just that file.
"""
import json
import shutil
import sys

from . import filaments as F
from . import threemf
from .export import export
from .print_prep import prep
from .project import Project, args


def pack(items, bed_w, bed_h, gap, can_join):
    """Guillotine packing, biggest first. items: [{"w", "h", ...}]. Returns plates: [[(item, x, y, turned)]]
    with x, y the lower-left corner of each footprint. can_join(plate_items, item) may refuse a plate."""
    plates = []                    # each: {"free": [(x, y, w, h)], "items": [(item, x, y, turned)]}
    left = []
    for it in sorted(items, key=lambda i: (-max(i["w"], i["h"]), -min(i["w"], i["h"]), i["label"])):
        if min(it["w"], it["h"]) > min(bed_w, bed_h) or max(it["w"], it["h"]) > max(bed_w, bed_h):
            left.append(it)
            continue
        for plate in plates + [None]:
            if plate is None:
                plate = {"free": [(0, 0, bed_w + gap, bed_h + gap)], "items": []}
                plates.append(plate)
            elif not can_join([i for i, *_ in plate["items"]], it):
                continue
            best = None                # (leftover short side, free index, turned)
            for fi, (fx, fy, fw, fh) in enumerate(plate["free"]):
                for turned in (False, True):
                    w, h = (it["h"], it["w"]) if turned else (it["w"], it["h"])
                    w, h = w + gap, h + gap
                    if w <= fw + 1e-6 and h <= fh + 1e-6:
                        score = min(fw - w, fh - h)
                        if best is None or score < best[0]:
                            best = (score, fi, turned, w, h)
            if best is None:
                continue
            _, fi, turned, w, h = best
            fx, fy, fw, fh = plate["free"].pop(fi)
            plate["items"].append((it, fx, fy, turned))
            if fw - w < fh - h:        # split the leftover along its longer side
                plate["free"] += [(fx + w, fy, fw - w, h), (fx, fy + h, fw, fh - h)]
            else:
                plate["free"] += [(fx + w, fy, fw - w, fh), (fx, fy + h, w, fh - h)]
            plate["free"] = [f for f in plate["free"] if f[2] > 1 and f[3] > 1]
            break
    return [p["items"] for p in plates if p["items"]], left


def build(pr, mix=False, slots=4, gap=6.0, margin=5.0, mix_settings=False, log=print):
    try:
        import numpy as np
        import trimesh
    except ImportError as e:
        raise SystemExit(f"studio.plates needs numpy and trimesh ({e.name} is missing): pip install -r requirements.txt")
    report, problems = prep(pr, log=lambda s: None)
    data = json.loads((pr.out / "print" / "report.json").read_text(encoding="utf-8"))
    m = pr.resolved()
    fils = m.get("filaments", {})
    bed = data["bed"]
    labels = {p["name"]: p.get("label") or p["name"] for p in m["parts"]}
    items = []
    for o in data["objects"]:
        parts = [(f["part"], f["filament"] or "") for f in o["files"]]
        key = tuple(sorted({fid or ("material:" + report[n]["material"]) for n, fid in parts}))
        mirrored = len(report[o["object"]]["files"]) > 1
        for copy in range(o["qty"]):
            for mir in ([False, True] if mirrored else [False]):
                items.append({"object": o["object"], "label": labels[o["object"]] + (" (mirrored)" if mir else ""), "copy": copy + 1,
                              "of": o["qty"], "w": o["size_mm"][0], "h": o["size_mm"][1], "z": o["size_mm"][2], "key": key,
                              "settings": o.get("settings") or "",
                              "files": [(n, fid, report[n]["files"][1 if mir else 0]) for n, fid in parts],
                              "weight_g": sum(report[n]["solid_weight_g"] for n, _ in parts)})
    bw, bh = bed[0] - 2 * margin, bed[1] - 2 * margin
    if mix:
        groups = {(): items}
        can_join = lambda on_plate, it: (len(set(it["key"]).union(*(i["key"] for i in on_plate))) <= slots
                                         and (mix_settings or all(i["settings"] == it["settings"] for i in on_plate)))
        too_many = [it["label"] for it in items if len(it["key"]) > slots]
        if too_many:
            problems.append(f"needs more than {slots} filaments in one object: {', '.join(sorted(set(too_many)))} (raise --slots)")
    else:
        groups = {}
        for it in items:
            groups.setdefault((it["key"], "" if mix_settings else it["settings"]), []).append(it)
        can_join = lambda on_plate, it: True
    out = pr.out / "print" / "plates"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    cx, cy = bed[0] / 2, bed[1] / 2
    plates = []
    classes = m.get("print_settings", {})
    for key in sorted(groups, key=str):
        packed, left = pack(groups[key], bw, bh, gap, can_join)
        for it in left:
            problems.append(f"{it['label']}: {it['w']} x {it['h']} mm does not fit a {bed[0]} x {bed[1]} mm bed with a {margin} mm margin")
        for placed in packed:
            n = len(plates) + 1
            # where each footprint ends up, then the whole group is centred on the bed
            rects = [(it, x, y, (it["h"], it["w"]) if turned else (it["w"], it["h"]), turned) for it, x, y, turned in placed]
            x0, y0 = min(r[1] for r in rects), min(r[2] for r in rects)
            x1, y1 = max(r[1] + r[3][0] for r in rects), max(r[2] + r[3][1] for r in rects)
            ox, oy = cx - (x0 + x1) / 2, cy - (y0 + y1) / 2
            by_fil, pieces, solids = {}, [], []
            for it, x, y, (w, h), turned in rects:
                tx, ty = x + ox + w / 2, y + oy + h / 2            # centre of this piece on the bed
                move = trimesh.transformations.translation_matrix([tx - cx, ty - cy, 0])
                if turned:
                    move = move @ trimesh.transformations.rotation_matrix(np.pi / 2, [0, 0, 1], [cx, cy, 0])
                inside = []
                for part, fid, file in it["files"]:
                    t = trimesh.load_mesh(pr.out / "print" / file, process=False)
                    t.apply_transform(move)
                    by_fil.setdefault(fid, []).append(t)
                    inside.append({"name": labels[part] if len(it["files"]) > 1 else it["label"], "material": fid or None, "mesh": t})
                solids.append({"name": it["label"] + (f" {it['copy']}/{it['of']}" if it["of"] > 1 else ""), "parts": inside})
                pieces.append({"object": it["object"], "label": it["label"], "copy": it["copy"], "of": it["of"], "turned": turned,
                               "x": round(tx - w / 2, 1), "y": round(ty - h / 2, 1), "w": round(w, 1), "h": round(h, 1), "z": it["z"],
                               "filaments": [fid for _, fid, _ in it["files"]], "weight_g": it["weight_g"], "settings": it["settings"]})
            folder = out / f"plate-{n}"
            folder.mkdir()
            files = []
            for fid, meshes in sorted(by_fil.items()):
                name = f"{fid or 'all'}.stl"
                whole = trimesh.util.concatenate(meshes)
                lo, hi = whole.bounds
                assert lo[0] > -0.01 and lo[1] > -0.01 and hi[0] < bed[0] + 0.01 and hi[1] < bed[1] + 0.01 and lo[2] > -0.05, \
                    f"plate {n}: {name} is off the bed ({lo}, {hi})"
                whole.export(folder / name)
                fil = fils.get(fid, {})
                files.append({"file": f"plate-{n}/{name}", "filament": fid or None, "label": fil.get("label") or fid or "(no filament chosen)",
                              "material": F.material(fil) if fil else None, "color": fil.get("color"), "slot": fil.get("slot")})
            for i, a in enumerate(pieces):                         # belt and braces: nothing overlaps, everything is on the bed
                assert a["x"] >= margin - 0.01 and a["y"] >= margin - 0.01 and a["x"] + a["w"] <= bed[0] - margin + 0.01 \
                    and a["y"] + a["h"] <= bed[1] - margin + 0.01, f"plate {n}: {a['label']} is outside the bed"
                for b in pieces[i + 1:]:
                    assert a["x"] + a["w"] + gap <= b["x"] + 0.01 or b["x"] + b["w"] + gap <= a["x"] + 0.01 \
                        or a["y"] + a["h"] + gap <= b["y"] + 0.01 or b["y"] + b["h"] + gap <= a["y"] + 0.01, f"plate {n}: {a['label']} and {b['label']} overlap"
            # the same plate as one 3MF file: every piece in place, its parts grouped, each with its filament as a material
            used = sorted((f for f in files if f["filament"]), key=lambda f: (f["slot"] is None, f["slot"] or 0, f["label"]))
            threemf.write(folder / f"plate-{n}.3mf", f"{m.get('name', 'model')}, plate {n}",
                          {f["filament"]: {"name": f["label"], "color": f["color"]} for f in used}, solids)
            families = sorted({F.family(f["material"]) for f in files if f["material"]})
            plates.append({"plate": n, "folder": f"plate-{n}", "threemf": f"plate-{n}/plate-{n}.3mf", "files": files, "pieces": pieces, "height_mm": max(p["z"] for p in pieces),
                           "solid_weight_g": round(sum(p["weight_g"] for p in pieces), 1), "material_families": families,
                           "settings": [{"id": s, **classes.get(s, {})} for s in sorted({p["settings"] for p in pieces}) if s]})
            log(f"  plate {n}: {len(pieces)} piece(s), {len(files)} filament(s), {plates[-1]['height_mm']:g} mm tall")
    result = {"bed": bed, "gap_mm": gap, "margin_mm": margin, "mix": mix, "slots": slots if mix else None, "plates": plates, "problems": problems}
    (out / "plates.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    (out / "plates.svg").write_text(drawing(result), encoding="utf-8")
    (out / "plates.md").write_text(plan(m, result), encoding="utf-8")
    return result


def drawing(r):
    """The plates side by side, seen from above (front of the bed at the bottom)."""
    bw, bh = r["bed"][0], r["bed"][1]
    pad, k = 14, 2.0
    n = max(1, len(r["plates"]))
    W, H = n * (bw * k + pad) + pad, bh * k + pad * 2 + 22
    esc = lambda s: str(s).replace("&", "&amp;").replace("<", "&lt;")
    S = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:g} {H:g}" width="{W:g}" height="{H:g}" font-family="system-ui, sans-serif">',
         f'<rect width="{W:g}" height="{H:g}" fill="#ffffff"/>']
    colors = {}
    for i, p in enumerate(r["plates"]):
        for f in p["files"]:
            colors[f["filament"]] = f["color"] or "#b8bcc4"
        x0, y0 = pad + i * (bw * k + pad), pad + 22
        S.append(f'<text x="{x0:g}" y="{pad + 12:g}" font-size="14" font-weight="700" fill="#1c1f24">Plate {p["plate"]}</text>')
        S.append(f'<rect x="{x0:g}" y="{y0:g}" width="{bw * k:g}" height="{bh * k:g}" fill="#f1f2f4" stroke="#1c1f24" stroke-width="1.5"/>')
        for q in p["pieces"]:
            x, y, w, h = x0 + q["x"] * k, y0 + (bh - q["y"] - q["h"]) * k, q["w"] * k, q["h"] * k
            S.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="3" fill="{colors.get(q["filaments"][0] or None, "#b8bcc4")}" stroke="#1c1f24"/>')
            for j, fid in enumerate(q["filaments"][1:]):               # the other filaments of a multi-filament object: small squares
                S.append(f'<rect x="{x + 4 + j * 12:g}" y="{y + 4:g}" width="9" height="9" fill="{colors.get(fid or None, "#b8bcc4")}" stroke="#1c1f24" stroke-width="0.8"/>')
            label = q["label"] + (f' {q["copy"]}/{q["of"]}' if q["of"] > 1 else "")
            size = min(13, w / max(1, len(label)) * 1.7, h * 0.6)
            S.append(f'<title>{esc(label)}</title>')
            if size >= 7:                                              # small pieces: no room for a name (the plan lists them)
                S.append(f'<text x="{x + w / 2:g}" y="{y + h / 2 + size * 0.35:g}" font-size="{size:.1f}" text-anchor="middle" fill="#111" '
                         f'stroke="#fff" stroke-width="2.5" paint-order="stroke">{esc(label)}</text>')
    S.append("</svg>")
    return "\n".join(S)


def plan(m, r):
    L = [f"# Print plates: {m.get('name', 'model')}", "",
         f"Bed {r['bed'][0]:g} x {r['bed'][1]:g} mm, pieces {r['gap_mm']:g} mm apart, {r['margin_mm']:g} mm from the edge. "
         + (f"Objects in different filaments share a plate, up to {r['slots']} filaments a plate." if r["mix"]
            else "Each plate holds objects that use the same filaments."), "",
         "![plates](plates.svg)", "",
         "**To use a plate:** open its `.3mf` file: the pieces arrive in place, parts grouped, each part's material named after "
         "its filament. Check each part got that filament (slicers differ in how much they take over) and don't auto-arrange. "
         "Or use the STL files: open all of a plate's at once, load them as one object made of several parts, and give each "
         "part (file) its filament.", ""]
    for p in r["plates"]:
        L += [f"## Plate {p['plate']}", "", f"{len(p['pieces'])} piece(s), {p['height_mm']:g} mm tall, {p['solid_weight_g']:g} g if solid. "
              f"One file: `{p['threemf']}`.", "",
              "| File | Filament | Material | Slot |", "|---|---|---|---|"]
        for f in p["files"]:
            L.append(f"| `{f['file']}` | {f['label']} | {f['material'] or '-'} | {f['slot'] if f['slot'] is not None else '-'} |")
        L += ["", "On it: " + ", ".join(q["label"] + (f" {q['copy']}/{q['of']}" if q["of"] > 1 else "") + (" (turned a quarter)" if q["turned"] else "")
                                         for q in p["pieces"]) + "."]
        for s in p.get("settings", []):
            L += ["", f"Print settings, **{s.get('label', s['id'])}**: " + "; ".join(f"{k} {v}" for k, v in s.items() if k not in ("id", "label"))
                  + (" (for: " + ", ".join(sorted({q["label"] for q in p["pieces"] if q["settings"] == s["id"]})) + ")" if len(p["settings"]) > 1 or any(not q["settings"] for q in p["pieces"]) else "")]
        if len(p["material_families"]) > 1:
            L += ["", f"Note: this plate mixes {' and '.join(p['material_families'])}: bed and chamber settings must suit all of them."]
        L.append("")
    for q in r["problems"]:
        L += [f"**Problem:** {q}", ""]
    return "\n".join(L)


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("--mix", action="store_true", help="multi-filament printer: let objects in different filaments share a plate")
    ap.add_argument("--slots", type=int, default=4, help="with --mix: most different filaments on one plate (default 4)")
    ap.add_argument("--mix-settings", action="store_true", help="let objects with different print settings share a plate (set them per object in the slicer)")
    ap.add_argument("--gap", type=float, default=6.0, help="space between pieces, mm (default 6)")
    ap.add_argument("--margin", type=float, default=5.0, help="space kept free at the bed edge, mm (default 5)")
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        export(pr, log=lambda s: None)
        r = build(pr, a.mix, a.slots, a.gap, a.margin, a.mix_settings)
    except Exception as e:
        print(f"PLATES FAILED\n{e}", file=sys.stderr)
        return 2
    for p in r["problems"]:
        print(f"PROBLEM: {p}")
    print(f"{len(r['plates'])} plate(s) in out/print/plates/ (plan: out/print/plates/plates.md, drawing: plates.svg)")
    return 1 if r["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
