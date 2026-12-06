"""A parts sheet for the model: what to print, what to buy, how much filament, and the assembly steps.

    python -m studio.sheet                  # out/sheet/parts.html, parts.md, parts.json, img/*.png
    python -m studio.sheet --no-pictures    # skip the pictures (quicker)
    python -m studio.sheet --outlines       # also out/sheet/outlines.html: every printed part's outline at real size
    python -m studio.sheet --builds 3       # shopping for three of them

Everything comes from the manifest and the exported meshes:
  printed parts   every part not marked "kind": "bought" or "print": false; quantity from "print": {"qty": n}
  bought parts    parts with "kind": "bought". Identical ones are counted together by their "item" text
                  (else their label); "qty": n on a part that draws n pieces at once
  hardware        things too small to model, from the manifest's top-level list:
                  "hardware": [{"item": "M3 x 8 screw", "qty": 4, "for": "lid to base", "note": "..."}]
  steps           the manifest's assembly steps
  shopping        out/sheet/buy.md: what to buy by supplier, in packs, with cost. Any hardware row or bought part
                  may carry "supplier", "price" (of one pack), "pack" (pieces in a pack, default 1), "url",
                  "status" ("have", "ordered": left out of what is still to buy). For rows the model prints
                  ("hardware": "$name") and to keep the parts list clean, the same fields can go in a table
                  keyed by the item's text: "buy": {"M3 heat-set insert": {"supplier": ..., "pack": 100, "price": 6}}
  outlines        with --outlines: each printed part's footprint as it lies on the bed, drawn 1:1, to lay loose
                  parts on and tell look-alikes apart. Print the page at 100 % and check its 50 mm bar.

Weights are for a solid part: an upper limit. A print with sparse infill uses less; the slicer has the real figure.
"""
import html
import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

from . import filaments as F
from .export import export
from .project import Project, args
from .render import VIEWS
from .scadrun import scad


BUY_FIELDS = ("supplier", "price", "pack", "url", "status")


def _printed(p):
    return p.get("kind") != "bought" and p.get("print") is not False


def hardware(m):
    """The manifest's hardware list as [{item, qty, for, note}]. Rows printed by the model are [item, qty, for, note]."""
    out = []
    for h in m.get("hardware", []):
        if isinstance(h, (list, tuple)):
            h = dict(zip(("item", "qty", "for", "note"), h))
        if not isinstance(h, dict) or not h.get("item"):
            raise ValueError(f'hardware: each row needs an item, as {{"item": ..., "qty": ...}} or [item, qty, for, note]: {h!r}')
        out.append({"item": str(h["item"]), "qty": int(h.get("qty", 1)), "for": h.get("for", ""), "note": h.get("note", ""),
                    **{k: h[k] for k in BUY_FIELDS if k in h}})
    return out


def shopping(m, d, builds=1):
    """Everything to buy as rows {item, qty, packs, pack, price, cost, supplier, url, status}, with the "buy" table laid over."""
    table = m.get("buy", {})
    rows = {}
    for src in d["bought"] + d["hardware"]:
        r = rows.setdefault(src["item"], {"item": src["item"], "qty": 0, "for": []})
        r["qty"] += src["qty"] * builds
        if src.get("for"):
            r["for"].append(src["for"])
        r.update({k: src[k] for k in BUY_FIELDS if k in src})
        r.update({k: v for k, v in table.get(src["item"], {}).items() if k in BUY_FIELDS})
    out = []
    for r in rows.values():
        pack = max(int(r.get("pack", 1)), 1)
        r["pack"], r["packs"] = pack, -(-r["qty"] // pack)
        r["cost"] = round(r["packs"] * r["price"], 2) if isinstance(r.get("price"), (int, float)) else None
        r["status"] = str(r.get("status", "to buy")).lower()
        r["supplier"] = r.get("supplier") or "(no supplier chosen)"
        out.append(r)
    return sorted(out, key=lambda r: (r["supplier"].startswith("("), r["supplier"].lower(), r["item"].lower()))


def buy_list(m, rows, builds=1):
    cur = m.get("currency", "")
    money = lambda v: f"{v:.2f}{' ' + cur if cur else ''}"
    L = [f"# Shopping list: {m.get('name', 'model')}" + (f" (x{builds})" if builds != 1 else ""), ""]
    todo = [r for r in rows if r["status"] not in ("have", "ordered")]
    total = sum(r["cost"] or 0 for r in todo)
    unpriced = [r["item"] for r in todo if r["cost"] is None]
    L += [f"Still to buy: {len(todo)} of {len(rows)} item(s)" + (f", {money(total)}" if total else "")
          + (f" plus {len(unpriced)} with no price" if unpriced else "") + ".", ""]
    for sup in dict.fromkeys(r["supplier"] for r in rows):
        mine = [r for r in rows if r["supplier"] == sup]
        sub = sum(r["cost"] or 0 for r in mine if r["status"] not in ("have", "ordered"))
        L += [f"## {sup}" + (f": {money(sub)}" if sub else ""), "", "| | Item | Need | Buy | Cost | For |", "|---|---|---|---|---|---|"]
        for r in mine:
            box = {"have": "have", "ordered": "ordered"}.get(r["status"], "[ ]")
            buy = f"{r['packs']} x pack of {r['pack']}" if r["pack"] > 1 else str(r["packs"])
            item = f"[{r['item']}]({r['url']})" if r.get("url") else r["item"]
            L.append(f"| {box} | {item} | {r['qty']} | {buy} | {money(r['cost']) if r['cost'] is not None else '-'} | {'; '.join(r['for'])} |")
        L.append("")
    return "\n".join(L)


def outlines(pr, out, log=print):
    """Each printed object's footprint as it lies on the bed, at real size: out/sheet/outline/*.svg and outlines.html."""
    import os
    from .print_prep import prep
    report, _ = prep(pr, log=lambda s: None)
    m = pr.resolved()
    by = {p["name"]: p for p in m["parts"]}
    folder = out / "outline"
    folder.mkdir(parents=True, exist_ok=True)
    mains = [n for n, r in report.items() if not r["printed_with"]]

    def one(n):
        src = folder / f"{n}.scad"
        rel = os.path.relpath(pr.out / "print" / f"{n}.stl", folder).replace(chr(92), "/")
        src.write_text(f'projection() import("{rel}", convexity = 10);\n', encoding="utf-8")
        scad(["-o", folder / f"{n}.svg", src])
        src.unlink()
        return n
    with ThreadPoolExecutor(4) as ex:
        done = list(ex.map(one, mains))
    e = html.escape
    H = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Outlines at real size</title><style>",
         "body{font:13px/1.4 system-ui,sans-serif;color:#1c1f24;margin:10mm}h1{font-size:18px;margin:0 0 2mm}",
         ".bar{width:50mm;height:3mm;background:#1c1f24;margin:2mm 0}.p{display:inline-block;margin:0 6mm 8mm 0;vertical-align:top;break-inside:avoid}",
         ".p img{display:block;border:0.2mm dashed #9aa1ab}@page{margin:8mm}",
         f"</style></head><body><h1>{e(m.get('name', 'model'))}: outlines at real size</h1>",
         "<div>Print at 100 % (no \"fit to page\"). This bar must measure 50 mm:</div><div class='bar'></div>"]
    for n in done:
        p, r = by[n], report[n]
        H.append(f"<div class='p'><img src='outline/{e(n)}.svg' alt=''><b>{e(p.get('label') or n)}</b>"
                 f"{' &middot; marked <b>' + e(p['id']) + '</b>' if p.get('id') else ''}"
                 f"{' &middot; x' + str(r['qty']) if r['qty'] != 1 else ''}<br>{r['size_mm'][0]:g} x {r['size_mm'][1]:g} mm, {r['size_mm'][2]:g} tall</div>")
    H.append("</body></html>")
    (out / "outlines.html").write_text("\n".join(H), encoding="utf-8")
    log(f"  {len(done)} outline(s)")
    return done


def collect(pr):
    """The sheet as data. Needs an export (out/view/)."""
    try:
        import trimesh
    except ImportError as e:
        raise SystemExit(f"studio.sheet needs numpy and trimesh ({e.name} is missing): pip install -r requirements.txt")
    m = pr.resolved()
    fils = m.get("filaments", {})
    printed, bought, reference, usage = [], {}, [], {}
    for p in m["parts"]:
        n = p["name"]
        t = trimesh.load(pr.view / f"{n}.stl", force="mesh")
        size = [round(float(v), 1) for v in t.extents]
        label = p.get("label") or n
        if p.get("kind") == "bought":
            key = p.get("item") or label
            b = bought.setdefault(key, {"item": key, "qty": 0, "parts": [], "size_mm": size, "note": p.get("note", ""),
                                        **{k: p[k] for k in BUY_FIELDS if k in p}})
            b["qty"] += p.get("qty", 1)
            b["parts"].append(n)
        elif p.get("print") is False:
            reference.append({"part": n, "label": label, "size_mm": size, "note": p.get("note", "")})
        else:
            spec = p.get("print") if isinstance(p.get("print"), dict) else {}
            fid = p.get("filament")
            fil = fils.get(fid, {})
            material = fil.get("material") or spec.get("material") or "PLA"
            vol = float(abs(t.volume)) / 1000
            qty = spec.get("qty", 1) * (2 if spec.get("mirror") else 1)
            row = {"part": n, "label": label, "id": p.get("id", ""), "qty": qty, "mirrored_copy": bool(spec.get("mirror")), "filament": fid,
                   "filament_label": fil.get("label") or fid or "", "material": material, "flexible": F.flexible(fil),
                   "printed_with": p.get("print_with"), "size_mm": size, "volume_cm3": round(vol, 2),
                   "solid_weight_g": round(vol * F.density(fil if fil else {"material": material}), 1), "note": p.get("note", "")}
            printed.append(row)
            u = usage.setdefault(fid or "", {"filament": fid, "label": fil.get("label") or fid or "(none chosen)", "material": material,
                                             "color": fil.get("color"), "solid_weight_g": 0, "parts": []})
            u["solid_weight_g"] = round(u["solid_weight_g"] + row["solid_weight_g"] * qty, 1)
            u["parts"].append(n)
    return {"name": m.get("name", ""), "description": m.get("description", ""),
            "printed": printed, "bought": list(bought.values()), "hardware": hardware(m), "reference": reference,
            "filaments": list(usage.values()), "steps": m.get("steps", []),
            "labels": {p["name"]: p.get("label") or p["name"] for p in m["parts"]}}


def pictures(pr, out, log=print):
    """One small picture per part, and one of the whole model. Returns {name: relative path}."""
    m = pr.manifest()
    img = out / "img"
    img.mkdir(parents=True, exist_ok=True)
    rx, ry, rz, proj = VIEWS["iso"]
    common = ["--viewall", "--autocenter", "--colorscheme=Tomorrow", f"--projection={proj}", f"--camera=0,0,0,{rx},{ry},{rz},0"]
    sel = m.get("selector", "part")

    def one(job):
        name, select, src, defines, size = job
        defs = ["-D", f"{sel}={json.dumps(select)}"]
        for k, v in defines.items():
            defs += ["-D", f"{k}={json.dumps(v)}"]
        scad(["-o", img / f"{name}.png", f"--imgsize={size[0]},{size[1]}", *common, *defs, src])
        return name

    jobs = [("assembly", m.get("assembly", "assembly"), pr.source(m), m.get("defines", {}), (900, 640))]
    jobs += [(p["name"], p.get("select", p["name"]), pr.source(m, p), {**m.get("defines", {}), **p.get("defines", {})}, (360, 270))
             for p in m["parts"]]
    with ThreadPoolExecutor(4) as ex:
        done = list(ex.map(one, jobs))
    log(f"  {len(done)} picture(s)")
    return {n: f"img/{n}.png" for n in done}


def _size(s):
    return " x ".join(f"{v:g}" for v in s)


def markdown(d, pics):
    L = [f"# {d['name']}: parts sheet", ""]
    if d["description"]:
        L += [d["description"], ""]
    if "assembly" in pics:
        L += [f"![{d['name']}]({pics['assembly']})", ""]
    pic = lambda n: f"![]({pics[n]})" if n in pics else ""
    if d["printed"]:
        L += ["## Print", "", "| | Part | Qty | Filament | Size (mm) | Solid weight | Notes |", "|---|---|---|---|---|---|---|"]
        for r in d["printed"]:
            notes = [f"printed as one object with {d['labels'].get(r['printed_with'], r['printed_with'])}"] if r["printed_with"] else []
            notes += ["one of them mirrored"] if r["mirrored_copy"] else []
            notes += ["flexible"] if r["flexible"] else []
            notes += [r["note"]] if r["note"] else []
            fil = f"{r['filament_label']} ({r['material']})" if r["filament_label"] else r["material"]
            L.append(f"| {pic(r['part'])} | **{r['label']}** `{r['part']}`{' marked ' + r['id'] if r['id'] else ''} | {r['qty']} | {fil} | {_size(r['size_mm'])} | "
                     f"{r['solid_weight_g']:g} g | {'; '.join(notes)} |")
        L.append("")
    if d["filaments"]:
        L += ["## Filament", "", "| Filament | Material | Solid weight | Parts |", "|---|---|---|---|"]
        for u in d["filaments"]:
            L.append(f"| {u['label']} | {u['material']} | {u['solid_weight_g']:g} g | {', '.join(d['labels'].get(n, n) for n in u['parts'])} |")
        L += ["", "Solid weight is the upper limit (quantities included). Sparse infill uses less: the slicer has the real figure.", ""]
    if d["bought"] or d["hardware"]:
        L += ["## Buy", "", "| | Item | Qty | Notes |", "|---|---|---|---|"]
        for b in d["bought"]:
            L.append(f"| {pic(b['parts'][0])} | **{b['item']}** | {b['qty']} | {'; '.join(x for x in [_size(b['size_mm']) + ' mm as modelled', b['note']] if x)} |")
        for h in d["hardware"]:
            L.append(f"| | **{h.get('item', '?')}** | {h.get('qty', 1)} | {'; '.join(str(x) for x in [h.get('for'), h.get('note')] if x)} |")
        L.append("")
    if d["reference"]:
        L += ["## Shown for reference (not printed, not bought)", ""]
        L += [f"- **{r['label']}**: {_size(r['size_mm'])} mm" + (f". {r['note']}" if r["note"] else "") for r in d["reference"]]
        L.append("")
    if d["steps"]:
        L += ["## Assembly", ""]
        for i, s in enumerate(d["steps"], 1):
            who = ", ".join(d["labels"].get(n, n) for n in s.get("parts", []))
            L.append(f"{i}. **{s.get('title', '')}**" + (f" ({who})" if who else "") + (f". {s['text']}" if s.get("text") else ""))
        L.append("")
    return "\n".join(L)


def page(d, pics):
    e = html.escape
    pic = lambda n: f'<img src="{e(pics[n])}" alt="">' if n in pics else ""
    H = [f"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>{e(d['name'])}: parts sheet</title><style>",
         "body{font:14px/1.45 system-ui,sans-serif;color:#1c1f24;max-width:960px;margin:24px auto;padding:0 16px}",
         "h1{margin:0 0 4px}h2{margin:28px 0 8px;border-bottom:2px solid #1c1f24;padding-bottom:3px}",
         "table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #d5d8dd;padding:6px 8px;text-align:left;vertical-align:middle}",
         "th{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:#5d6570}td img{width:120px;display:block}",
         ".hero{max-width:520px;width:100%}.q{font-weight:700;font-size:16px;white-space:nowrap}.sw{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:5px;border:1px solid #0003}",
         "code{color:#5d6570;font-size:12px}.note{color:#5d6570;font-size:12px}li{margin:6px 0}",
         "@media print{body{margin:0}h2{break-after:avoid}tr{break-inside:avoid}}",
         f"</style></head><body><h1>{e(d['name'])}</h1><div class='note'>{e(d['description'])}</div>"]
    if "assembly" in pics:
        H.append(f"<img class='hero' src='{e(pics['assembly'])}' alt=''>")
    colors = {u["filament"]: u.get("color") for u in d["filaments"]}
    sw = lambda fid: f"<span class='sw' style='background:{e(colors[fid])}'></span>" if colors.get(fid) else ""
    if d["printed"]:
        H.append("<h2>Print</h2><table><tr><th></th><th>Part</th><th>Qty</th><th>Filament</th><th>Size (mm)</th><th>Solid weight</th><th>Notes</th></tr>")
        for r in d["printed"]:
            notes = [f"printed as one object with {d['labels'].get(r['printed_with'], r['printed_with'])}"] if r["printed_with"] else []
            notes += ["one of them mirrored"] if r["mirrored_copy"] else []
            notes += ["flexible"] if r["flexible"] else []
            notes += [r["note"]] if r["note"] else []
            fil = f"{r['filament_label']} ({r['material']})" if r["filament_label"] else r["material"]
            H.append(f"<tr><td>{pic(r['part'])}</td><td><b>{e(r['label'])}</b><br><code>{e(r['part'])}</code>{' &middot; marked <b>' + e(r['id']) + '</b>' if r['id'] else ''}</td><td class='q'>{r['qty']} &times;</td>"
                     f"<td>{sw(r['filament'])}{e(fil)}</td><td>{e(_size(r['size_mm']))}</td><td>{r['solid_weight_g']:g} g</td><td>{e('; '.join(notes))}</td></tr>")
        H.append("</table>")
    if d["filaments"]:
        H.append("<h2>Filament</h2><table><tr><th>Filament</th><th>Material</th><th>Solid weight</th><th>Parts</th></tr>")
        for u in d["filaments"]:
            H.append(f"<tr><td>{sw(u['filament'])}{e(u['label'])}</td><td>{e(u['material'])}</td><td>{u['solid_weight_g']:g} g</td>"
                     f"<td>{e(', '.join(d['labels'].get(n, n) for n in u['parts']))}</td></tr>")
        H.append("</table><p class='note'>Solid weight is the upper limit (quantities included). Sparse infill uses less: the slicer has the real figure.</p>")
    if d["bought"] or d["hardware"]:
        H.append("<h2>Buy</h2><table><tr><th></th><th>Item</th><th>Qty</th><th>Notes</th></tr>")
        for b in d["bought"]:
            H.append(f"<tr><td>{pic(b['parts'][0])}</td><td><b>{e(b['item'])}</b></td><td class='q'>{b['qty']} &times;</td>"
                     f"<td>{e('; '.join(x for x in [_size(b['size_mm']) + ' mm as modelled', b['note']] if x))}</td></tr>")
        for h in d["hardware"]:
            H.append(f"<tr><td></td><td><b>{e(str(h.get('item', '?')))}</b></td><td class='q'>{e(str(h.get('qty', 1)))} &times;</td>"
                     f"<td>{e('; '.join(str(x) for x in [h.get('for'), h.get('note')] if x))}</td></tr>")
        H.append("</table>")
    if d["reference"]:
        H.append("<h2>Shown for reference (not printed, not bought)</h2><ul>")
        H += [f"<li><b>{e(r['label'])}</b>: {e(_size(r['size_mm']))} mm{'. ' + e(r['note']) if r['note'] else ''}</li>" for r in d["reference"]]
        H.append("</ul>")
    if d["steps"]:
        H.append("<h2>Assembly</h2><ol>")
        for s in d["steps"]:
            who = ", ".join(d["labels"].get(n, n) for n in s.get("parts", []))
            H.append(f"<li><b>{e(s.get('title', ''))}</b>{' (' + e(who) + ')' if who else ''}{'. ' + e(s['text']) if s.get('text') else ''}</li>")
        H.append("</ol>")
    H.append("</body></html>")
    return "\n".join(H)


def build(pr, with_pictures=True, with_outlines=False, builds=1, log=print):
    d = collect(pr)
    out = pr.out / "sheet"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    pics = pictures(pr, out, log) if with_pictures else {}
    (out / "parts.json").write_text(json.dumps(d, indent=1), encoding="utf-8")
    (out / "parts.md").write_text(markdown(d, pics), encoding="utf-8")
    (out / "parts.html").write_text(page(d, pics), encoding="utf-8")
    d["shopping"] = shopping(pr.resolved(), d, builds)
    if d["shopping"]:
        (out / "buy.md").write_text(buy_list(pr.resolved(), d["shopping"], builds), encoding="utf-8")
        (out / "buy.json").write_text(json.dumps(d["shopping"], indent=1), encoding="utf-8")
    if with_outlines:
        outlines(pr, out, log)
    return d


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("--no-pictures", action="store_true", help="skip the part pictures")
    ap.add_argument("--outlines", action="store_true", help="also draw every printed part's outline at real size")
    ap.add_argument("--builds", type=int, default=1, help="how many of the model the shopping list is for")
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        export(pr, log=lambda s: None)
        d = build(pr, not a.no_pictures, a.outlines, max(a.builds, 1))
    except Exception as e:
        print(f"SHEET FAILED\n{e}", file=sys.stderr)
        return 2
    print(f"{sum(r['qty'] for r in d['printed'])} piece(s) to print in {len(d['printed'])} part(s), "
          f"{sum(b['qty'] for b in d['bought']) + sum(h.get('qty', 1) for h in d['hardware'])} to buy, "
          f"{sum(u['solid_weight_g'] for u in d['filaments']):.0f} g of filament at most")
    print("out/sheet/parts.html  (open it in a browser, or print it)\nout/sheet/parts.md\nout/sheet/parts.json"
          + ("\nout/sheet/buy.md  (shopping list by supplier)" if d["shopping"] else "")
          + ("\nout/sheet/outlines.html  (print at 100 %)" if a.outlines else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
