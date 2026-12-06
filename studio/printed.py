"""Keep track of what has been printed, and say what needs printing again after the model changed.

    python -m studio.printed                       # status: what is printed, what changed since, what is still to print
    python -m studio.printed mark lid base         # these have been printed as the model is now
    python -m studio.printed mark --all [--note "first set, PETG"]
    python -m studio.printed unmark lid

The record is model/printed.json (commit it with the model). For each printed object it holds the date and the
shape that was printed: volume, size and surface area of every part of the object. Status compares that with
the model as it is now, so a change to a dimension shows up as "CHANGED since it was printed" with what moved,
and an edit that leaves a part's shape alone does not.

A part that changed is not always worth printing again: the status says how much it changed; you decide, and
`mark` it again if the old print will do.
"""
import datetime
import json
import sys

from .export import export
from .print_prep import groups
from .project import Project, args, subcommands


def shapes(pr, m):
    """{object: {"parts": {part: {volume_mm3, size_mm, area_mm2}}, "qty": n, "label": ...}} for everything that is printed."""
    try:
        import trimesh
    except ImportError as e:
        raise SystemExit(f"studio.printed needs numpy and trimesh ({e.name} is missing): pip install -r requirements.txt")
    out = {}
    for main, extra in groups(m):
        spec = main.get("print") if isinstance(main.get("print"), dict) else {}
        parts = {}
        for p in [main] + extra:
            t = trimesh.load_mesh(pr.view / f"{p['name']}.stl", process=True)
            parts[p["name"]] = {"volume_mm3": round(float(abs(t.volume)), 1), "size_mm": [round(float(v), 2) for v in t.extents],
                                "area_mm2": round(float(t.area), 1), "filament": p.get("filament")}
        out[main["name"]] = {"parts": parts, "qty": spec.get("qty", 1) * (2 if spec.get("mirror") else 1), "label": main.get("label") or main["name"]}
    return out


def _changes(then, now):
    """What differs between a recorded object and the current one, as short texts. Empty: the same shape."""
    out = []
    for n in sorted(set(then) | set(now)):
        a, b = then.get(n), now.get(n)
        if a is None or b is None:
            out.append(f"{n} {'added' if a is None else 'removed'}")
            continue
        bits = []
        for i, axis in enumerate("xyz"):
            d = b["size_mm"][i] - a["size_mm"][i]
            if abs(d) > 0.02:
                bits.append(f"{axis} {d:+.2f} mm")
        dv = b["volume_mm3"] - a["volume_mm3"]
        if abs(dv) > max(0.5, 2e-4 * a["volume_mm3"]):
            bits.append(f"volume {dv:+.0f} mm^3")
        elif not bits and abs(b["area_mm2"] - a["area_mm2"]) > max(0.5, 2e-4 * a["area_mm2"]):
            bits.append("shape changed (same size and volume)")
        if a.get("filament") != b.get("filament"):
            bits.append(f"filament {a.get('filament') or 'none'} -> {b.get('filament') or 'none'}")
        if bits:
            out.append(f"{n}: " + ", ".join(bits))
    return out


def _read(pr):
    f = pr.model / "printed.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def status(pr, log=print):
    m = pr.resolved()
    now, rec = shapes(pr, m), _read(pr)
    rows = []
    for n, o in now.items():
        r = rec.get(n)
        if not r:
            rows.append({"object": n, "state": "to print", "qty": o["qty"], "changes": []})
            continue
        ch = _changes(r["parts"], o["parts"])
        short = max(o["qty"] - r.get("qty", 1), 0)
        rows.append({"object": n, "state": "changed" if ch else ("more needed" if short else "printed"), "qty": o["qty"], "printed_qty": r.get("qty", 1),
                     "date": r.get("date"), "note": r.get("note", ""), "changes": ch})
    for r in rows:
        if r["state"] == "printed":
            log(f"  {r['object']}: printed {r['date']}" + (f" x{r['printed_qty']}" if r["printed_qty"] != 1 else "") + (f" ({r['note']})" if r["note"] else ""))
        elif r["state"] == "more needed":
            log(f"  {r['object']}: {r['printed_qty']} of {r['qty']} printed ({r['date']}): {r['qty'] - r['printed_qty']} more to print")
        elif r["state"] == "changed":
            log(f"  {r['object']}: CHANGED since it was printed on {r['date']}: " + "; ".join(r["changes"]))
        else:
            log(f"  {r['object']}: not printed yet" + (f" (x{r['qty']})" if r["qty"] != 1 else ""))
    gone = [n for n in rec if n not in now]
    if gone:
        log(f"  no longer in the model (printed before): {', '.join(gone)}")
    todo = [r["object"] for r in rows if r["state"] != "printed"]
    log("everything printed is up to date" if not todo else f"to print: {' '.join(todo)}    (python -m studio.print_prep {' '.join(todo)})")
    (pr.out / "printed-status.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return rows


def mark(pr, names, everything=False, qty=None, note="", log=print):
    m = pr.resolved()
    now, rec = shapes(pr, m), _read(pr)
    owner = {p: n for n, o in now.items() for p in o["parts"]}        # a part printed with another counts as its object
    names = list(now) if everything else [owner.get(n, n) for n in names]
    bad = [n for n in names if n not in now]
    if bad:
        raise SystemExit(f"not a printed part: {', '.join(bad)}. Printed parts: {', '.join(now)}")
    for n in dict.fromkeys(names):
        rec[n] = {"date": datetime.date.today().isoformat(), "qty": qty or now[n]["qty"], "parts": now[n]["parts"], **({"note": note} if note else {})}
        log(f"  {n}: recorded as printed" + (f" x{rec[n]['qty']}" if rec[n]["qty"] != 1 else ""))
    (pr.model / "printed.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8", newline="\n")


def unmark(pr, names, log=print):
    rec = _read(pr)
    for n in names:
        log(f"  {n}: " + ("record removed" if rec.pop(n, None) else "was not recorded"))
    (pr.model / "printed.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8", newline="\n")


def main():
    ap = args(__doc__.split("\n")[0])
    sub = subcommands(ap, dest="cmd")
    sub.add_parser("status", help="what is printed, changed, still to print (the default)")
    k = sub.add_parser("mark", help="record parts as printed, as the model is now")
    k.add_argument("parts", nargs="*")
    k.add_argument("--all", action="store_true")
    k.add_argument("--qty", type=int, help="how many were printed (default: all the model needs)")
    k.add_argument("--note", default="")
    u = sub.add_parser("unmark", help="forget that parts were printed")
    u.add_argument("parts", nargs="+")
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        export(pr, log=lambda s: None)
        if a.cmd == "mark":
            if not a.parts and not a.all:
                ap.error("mark: name the parts, or --all")
            mark(pr, a.parts, a.all, a.qty, a.note)
        elif a.cmd == "unmark":
            unmark(pr, a.parts)
        else:
            status(pr)
    except Exception as e:
        print(f"PRINTED FAILED\n{e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
