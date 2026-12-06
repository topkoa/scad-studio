"""Pack the print files onto plates: one plate = one print job.

    python -m studio.plates                    # one filament set per plate (any printer)
    python -m studio.plates --mix --slots 4    # multi-filament printer: objects in different filaments share a plate
    python -m studio.plates --gap 8 --margin 10
    python -m studio.plates --boxes            # pack the box round each piece instead of its real outline

-> out/print/plates/plate-1/plate-1.3mf       the whole plate in one file: every piece in place, its parts grouped,
                                              each part carrying its filament as a named, coloured material
   out/print/plates/plate-1/<filament>.stl    the same plate as one STL per filament, in place
   out/print/plates/plates.md                 the plan: what is on each plate, in which filament
   out/print/plates/plates.svg                a drawing of the plates
   out/print/plates/plates.json               the same as data

It runs studio.print_prep first, so every object is already turned the best way up; quantities ("print":
{"qty": n}) and mirrored copies are laid out as separate pieces. Pieces are kept `--gap` mm apart and
`--margin` mm from the bed edge, and may be turned in quarter turns to fit. They are packed by the outline of
what they cover on the bed, so a small piece can go in the crook of an L or inside a ring; the gap is measured
between the outlines. --boxes packs the box round each piece instead (for printing objects one at a time).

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
    return [[(it, x, y, 1 if turned else 0, None) for it, x, y, turned in p["items"]] for p in plates if p["items"]], left


def shadow(np, meshes, step=0.5, density=4.0):
    """Points (x, y) covering what the meshes cover on the bed: every corner, every edge at `step` mm, and
    `density` points per mm^2 scattered over the faces (always the same ones: the scatter is seeded)."""
    rng = np.random.default_rng(0)
    out = []
    for t in meshes:
        tri = np.asarray(t.triangles)[:, :, :2]
        out.append(tri.reshape(-1, 2))
        for a, b in ((0, 1), (1, 2), (2, 0)):
            d = tri[:, b] - tri[:, a]
            n = np.ceil(np.linalg.norm(d, axis=1) / step).astype(int)
            idx = np.flatnonzero(n > 1)
            cnt = n[idx] - 1
            if cnt.sum():
                first = np.repeat(np.cumsum(cnt) - cnt, cnt)
                frac = (np.arange(cnt.sum()) - first + 1) / np.repeat(n[idx], cnt)
                rows = np.repeat(idx, cnt)
                out.append(tri[rows, a] + d[rows] * frac[:, None])
        e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
        area = 0.5 * np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
        rows = np.repeat(np.arange(len(tri)), np.ceil(area * density).astype(int) * (area > 1e-4))
        u, v = rng.random(len(rows)), rng.random(len(rows))
        over = u + v > 1
        u[over], v[over] = 1 - u[over], 1 - v[over]
        out.append(tri[rows, 0] + e1[rows] * u[:, None] + e2[rows] * v[:, None])
    pts = np.vstack(out)
    return np.unique(np.round(pts * 4) / 4, axis=0)              # a quarter of a millimetre is fine enough


def quarter_turns(np, pts, k):
    """The points turned k quarter turns anticlockwise about the origin."""
    for _ in range(k % 4):
        pts = pts @ np.array([[0.0, 1.0], [-1.0, 0.0]])
    return pts


def raster(np, ndimage, pts, cell):
    """The cells the points fall in, as [row = y, column = x] from the points' lower-left corner. Pinholes
    between scattered points are closed; real holes (the middle of a ring) stay open."""
    lo = pts.min(0)
    wc, hc = (max(1, int(np.ceil(v / cell - 1e-6))) for v in pts.max(0) - lo)
    ij = np.floor((pts - lo) / cell).astype(int)
    grid = np.zeros((hc + 2, wc + 2), bool)
    grid[np.clip(ij[:, 1], 0, hc - 1) + 1, np.clip(ij[:, 0], 0, wc - 1) + 1] = True
    return ndimage.binary_closing(grid, structure=np.ones((3, 3), bool))[1:-1, 1:-1]


def nest(items, bed_w, bed_h, gap, can_join, cell=1.0):
    """Packing by real outline, biggest first: each piece goes, in whichever of four quarter turns suits, where
    it makes the plate's occupied rectangle grow least, so a small piece can sit in the crook of an L or inside
    a ring. items: [{"pts": points from shadow(), ...}]. Returns plates [[(item, x, y, quarter turns, cells)]]
    with x, y the lower-left corner of the turned piece, and the items that fit no plate."""
    import numpy as np
    from scipy import ndimage, signal
    reach = gap / cell + 1.5                                     # in cells; the 1.5 covers the coarseness of the grid
    p = int(np.ceil(reach))
    yy, xx = np.mgrid[-p:p + 1, -p:p + 1]
    disc = xx * xx + yy * yy <= reach * reach
    wc_bed, hc_bed = int(bed_w / cell + 1e-6), int(bed_h / cell + 1e-6)
    for it in items:
        it["turns"] = []
        for k in range(4):
            foot = raster(np, ndimage, quarter_turns(np, it["pts"], k), cell)
            if k >= 2 and foot.shape == it["feet"][k - 2].shape and (foot == it["feet"][k - 2]).all():
                it.setdefault("feet", []).append(foot)           # the same turned half round: nothing new to try
                continue
            it.setdefault("feet", []).append(foot)
            if foot.shape[0] <= hc_bed and foot.shape[1] <= wc_bed:
                wide = ndimage.binary_dilation(np.pad(foot, p), structure=disc)
                it["turns"].append((k, foot, wide[::-1, ::-1].astype(float)))
        it["cells"] = int(it["feet"][0].sum())
    plates, left = [], []
    for it in sorted(items, key=lambda i: (-i["cells"], i["label"], i["copy"])):
        if not it["turns"]:
            left.append(it)
            continue
        for plate in plates + [None]:
            if plate is None:
                plate = {"occ": np.zeros((hc_bed + 2 * p, wc_bed + 2 * p)), "items": [], "x1": 0, "y1": 0}
                plates.append(plate)
            elif not can_join([i for i, *_ in plate["items"]], it):
                continue
            best = None                                          # (score, gx, gy, k, foot)
            for k, foot, wide in it["turns"]:
                free = signal.fftconvolve(plate["occ"], wide, mode="valid") < 0.5
                if not free.any():
                    continue
                gy, gx = np.nonzero(free)
                hc, wc = foot.shape
                score = np.maximum(plate["x1"], gx + wc) * np.maximum(plate["y1"], gy + hc) + (gx + gy) * 1e-4
                i = int(np.argmin(score))
                if best is None or score[i] < best[0] - 1e-9:
                    best = (float(score[i]), int(gx[i]), int(gy[i]), k, foot)
            if best is None:
                continue
            _, gx, gy, k, foot = best
            hc, wc = foot.shape
            plate["occ"][gy + p:gy + p + hc, gx + p:gx + p + wc] += foot
            plate["x1"], plate["y1"] = max(plate["x1"], gx + wc), max(plate["y1"], gy + hc)
            plate["items"].append((it, gx * cell, gy * cell, k, foot))
            break
    return [pl["items"] for pl in plates if pl["items"]], left


def build(pr, mix=False, slots=4, gap=6.0, margin=5.0, mix_settings=False, log=print, boxes=False):
    try:
        import numpy as np
        import trimesh
    except ImportError as e:
        raise SystemExit(f"studio.plates needs numpy and trimesh ({e.name} is missing): pip install -r requirements.txt")
    if not boxes:
        try:
            from scipy.spatial import cKDTree
        except ImportError:
            raise SystemExit("studio.plates packs by outline with scipy, which is missing: pip install -r requirements.txt (or use --boxes)")
    report, problems = prep(pr, log=lambda s: None)
    data = json.loads((pr.out / "print" / "report.json").read_text(encoding="utf-8"))
    m = pr.resolved()
    fils = m.get("filaments", {})
    bed = data["bed"]
    labels = {p["name"]: p.get("label") or p["name"] for p in m["parts"]}
    tint = {p["name"]: p.get("color") for p in m["parts"]}
    items, loaded = [], {}

    def mesh(file):
        if file not in loaded:
            loaded[file] = trimesh.load_mesh(pr.out / "print" / file, process=False)
        return loaded[file]

    def outline(files):
        """What a piece covers on the bed: its real shadow, or with --boxes the corners of the box round it."""
        meshes = [mesh(f) for _, _, f in files]
        if not boxes:
            return shadow(np, meshes)
        lo, hi = np.min([t.bounds[0] for t in meshes], axis=0), np.max([t.bounds[1] for t in meshes], axis=0)
        return np.array([[x, y] for x in (lo[0], hi[0]) for y in (lo[1], hi[1])])

    for o in data["objects"]:
        parts = [(f["part"], f["filament"] or "") for f in o["files"]]
        key = tuple(sorted({fid or ("material:" + report[n]["material"]) for n, fid in parts}))
        mirrored = len(report[o["object"]]["files"]) > 1
        for copy in range(o["qty"]):
            for mir in ([False, True] if mirrored else [False]):
                files = [(n, fid, report[n]["files"][1 if mir else 0]) for n, fid in parts]
                pts = outline(files) if copy == 0 else items[-(2 if mirrored else 1)]["pts"]
                w, h = (float(v) for v in pts.max(0) - pts.min(0))
                items.append({"object": o["object"], "label": labels[o["object"]] + (" (mirrored)" if mir else ""), "copy": copy + 1,
                              "of": o["qty"], "w": w, "h": h, "z": o["size_mm"][2], "key": key,
                              "settings": o.get("settings") or "", "files": files, "pts": pts,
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
    plates, shapes = [], {}                                        # shapes: (plate, piece index) -> (cells or None, points in place)
    classes = m.get("print_settings", {})
    for key in sorted(groups, key=str):
        packed, left = (pack if boxes else nest)(groups[key], bw, bh, gap, can_join)
        for it in left:
            problems.append(f"{it['label']}: {it['w']:.1f} x {it['h']:.1f} mm does not fit a {bed[0]} x {bed[1]} mm bed with a {margin} mm margin")
        for placed in packed:
            n = len(plates) + 1
            # where each footprint ends up, then the whole group is centred on the bed
            rects = [(it, x, y, (it["h"], it["w"]) if k % 2 else (it["w"], it["h"]), k, foot) for it, x, y, k, foot in placed]
            x0, y0 = min(r[1] for r in rects), min(r[2] for r in rects)
            x1, y1 = max(r[1] + r[3][0] for r in rects), max(r[2] + r[3][1] for r in rects)
            ox, oy = cx - (x0 + x1) / 2, cy - (y0 + y1) / 2
            by_fil, pieces, solids = {}, [], []
            for it, x, y, (w, h), k, foot in rects:
                turned = quarter_turns(np, it["pts"], k)           # turn about the origin, then put its corner in place
                where = np.array([x + ox, y + oy]) - turned.min(0)
                move = trimesh.transformations.translation_matrix([where[0], where[1], 0]) \
                    @ trimesh.transformations.rotation_matrix(k * np.pi / 2, [0, 0, 1])
                shapes[(n, len(pieces))] = (foot, turned + where)
                inside = []
                for part, fid, file in it["files"]:
                    t = mesh(file).copy()
                    t.apply_transform(move)
                    by_fil.setdefault(fid, []).append(t)
                    inside.append({"name": labels[part] if len(it["files"]) > 1 else it["label"], "material": fid or None, "mesh": t})
                solids.append({"name": it["label"] + (f" {it['copy']}/{it['of']}" if it["of"] > 1 else ""), "parts": inside})
                pieces.append({"object": it["object"], "label": it["label"], "copy": it["copy"], "of": it["of"], "turned": k % 2 == 1, "color": tint.get(it["object"]),
                               "turn_deg": 90 * k, "x": round(x + ox, 1), "y": round(y + oy, 1), "w": round(w, 1), "h": round(h, 1), "z": it["z"],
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
                for j, b in enumerate(pieces[i + 1:], i + 1):
                    apart = a["x"] + a["w"] + gap <= b["x"] + 0.06 or b["x"] + b["w"] + gap <= a["x"] + 0.06 \
                        or a["y"] + a["h"] + gap <= b["y"] + 0.06 or b["y"] + b["h"] + gap <= a["y"] + 0.06
                    if not apart and not boxes:                    # their boxes are closer than the gap: measure the shapes themselves
                        near = float(cKDTree(shapes[(n, i)][1]).query(shapes[(n, j)][1])[0].min())
                        apart = near >= gap - 0.5
                    assert apart, f"plate {n}: {a['label']} and {b['label']} are closer than {gap:g} mm"
            # the same plate as one 3MF file: every piece in place, its parts grouped, each with its filament as a material
            used = sorted((f for f in files if f["filament"]), key=lambda f: (f["slot"] is None, f["slot"] or 0, f["label"]))
            threemf.write(folder / f"plate-{n}.3mf", f"{m.get('name', 'model')}, plate {n}",
                          {f["filament"]: {"name": f["label"], "color": f["color"]} for f in used}, solids)
            families = sorted({F.family(f["material"]) for f in files if f["material"]})
            plates.append({"plate": n, "folder": f"plate-{n}", "threemf": f"plate-{n}/plate-{n}.3mf", "files": files, "pieces": pieces, "height_mm": max(p["z"] for p in pieces),
                           "solid_weight_g": round(sum(p["weight_g"] for p in pieces), 1), "material_families": families,
                           "settings": [{"id": s, **classes.get(s, {})} for s in sorted({p["settings"] for p in pieces}) if s]})
            log(f"  plate {n}: {len(pieces)} piece(s), {len(files)} filament(s), {plates[-1]['height_mm']:g} mm tall")
    result = {"bed": bed, "gap_mm": gap, "margin_mm": margin, "packed_by": "box" if boxes else "outline", "mix": mix, "slots": slots if mix else None, "plates": plates, "problems": problems}
    (out / "plates.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    (out / "plates.svg").write_text(drawing(result, shapes), encoding="utf-8")
    (out / "plates.md").write_text(plan(m, result), encoding="utf-8")
    return result


def drawing(r, shapes=None, cell=1.0):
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
            fill = colors.get(q["filaments"][0]) if q["filaments"][0] else q.get("color") or "#b8bcc4"   # no filament chosen: the part's colour
            lx, ly, room = x + w / 2, y + h / 2, min(w, h * 2)         # where the name goes, and how wide it may be
            foot, pts = (shapes or {}).get((p["plate"], p["pieces"].index(q)), (None, None))
            if foot is None:
                S.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="3" fill="{fill}" stroke="#1c1f24"/>')
            else:                                                      # the real outline: one strip per run of cells
                px, py = (float(v) for v in pts.min(0))
                d = []
                for j, row in enumerate(foot):
                    edges = [int(v) for v in (row[1:] != row[:-1]).nonzero()[0] + 1]
                    edges = ([0] if row[0] else []) + edges + ([len(row)] if row[-1] else [])
                    for a, b in zip(edges[::2], edges[1::2]):
                        d.append(f"M{x0 + (px + a * cell) * k:.1f} {y0 + (bh - py - (j + 1) * cell) * k:.1f}h{(b - a) * cell * k:.1f}v{cell * k:.1f}h{-(b - a) * cell * k:.1f}z")
                S.append(f'<path d="{"".join(d)}" fill="{fill}" stroke="#1c1f24" stroke-width="2.4" stroke-linejoin="round"/>')
                S.append(f'<path d="{"".join(d)}" fill="{fill}" stroke="{fill}" stroke-width="0.6"/>')
                from scipy import ndimage                              # the name goes where the shape is widest, not in a hole
                import numpy as np
                deep = ndimage.distance_transform_edt(np.pad(foot, 1))[1:-1, 1:-1]
                best = (0.0, 0.0, 0, 0, 0, 1.0)                        # (room, depth there, row, start, length, cells in from the edge)
                for inner in (3.0, 2.0, 1.0):                          # a long run a little inside beats a short one deep inside
                    for j, row in enumerate(deep >= inner):
                        edges = np.flatnonzero(np.diff(np.concatenate([[0], row.astype(int), [0]])))
                        for a, b in zip(edges[::2], edges[1::2]):
                            best = max(best, (float(min(b - a, 40) * inner), float(deep[j, (a + b) // 2]), j, int(a), int(b - a), inner))
                _, _, j, a, run, inner = best
                lx, ly = x0 + (px + (a + run / 2) * cell) * k, y0 + (bh - py - (j + 0.5) * cell) * k
                room = (run + 2 * inner) * cell * k * 0.9
            label = q["label"] + (f' {q["copy"]}/{q["of"]}' if q["of"] > 1 else "")
            size = min(13, room / max(1, len(label)) * 1.7, h * 0.6)
            left = lx - (len(label) * size * 0.3 if size >= 7 else 0)
            for j, fid in enumerate(q["filaments"][1:]):               # the other filaments of a multi-filament object: small squares before the name
                S.append(f'<rect x="{left - 12 * (j + 1):g}" y="{ly - 4.5:g}" width="9" height="9" fill="{colors.get(fid or None, "#b8bcc4")}" stroke="#1c1f24" stroke-width="0.8"/>')
            S.append(f'<title>{esc(label)}</title>')
            if size >= 7:                                              # small pieces: no room for a name (the plan lists them)
                S.append(f'<text x="{lx:g}" y="{ly + size * 0.35:g}" font-size="{size:.1f}" text-anchor="middle" fill="#111" '
                         f'stroke="#fff" stroke-width="2.5" paint-order="stroke">{esc(label)}</text>')
    S.append("</svg>")
    return "\n".join(S)


def plan(m, r):
    L = [f"# Print plates: {m.get('name', 'model')}", "",
         f"Bed {r['bed'][0]:g} x {r['bed'][1]:g} mm, pieces {r['gap_mm']:g} mm apart, {r['margin_mm']:g} mm from the edge. "
         + (f"Objects in different filaments share a plate, up to {r['slots']} filaments a plate." if r["mix"]
            else "Each plate holds objects that use the same filaments.")
         + (" Pieces are packed by their real outline, so one may sit in the crook of another." if r.get("packed_by") == "outline" else ""), "",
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
        L += ["", "On it: " + ", ".join(q["label"] + (f" {q['copy']}/{q['of']}" if q["of"] > 1 else "") + ({0: "", 90: " (turned a quarter)", 180: " (turned half round)", 270: " (turned three quarters)"}[q.get("turn_deg", 90 if q["turned"] else 0)])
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
    ap.add_argument("--boxes", action="store_true", help="pack each piece as the box round it, not by its real outline")
    ap.add_argument("--gap", type=float, default=6.0, help="space between pieces, mm (default 6)")
    ap.add_argument("--margin", type=float, default=5.0, help="space kept free at the bed edge, mm (default 5)")
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        export(pr, log=lambda s: None)
        r = build(pr, a.mix, a.slots, a.gap, a.margin, a.mix_settings, boxes=a.boxes)
    except Exception as e:
        print(f"PLATES FAILED\n{e}", file=sys.stderr)
        return 2
    for p in r["problems"]:
        print(f"PROBLEM: {p}")
    print(f"{len(r['plates'])} plate(s) in out/print/plates/ (plan: out/print/plates/plates.md, drawing: plates.svg)")
    return 1 if r["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
