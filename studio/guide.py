"""An assembly guide with a picture for every step.

    python -m studio.guide [--project DIR] [--size 1000x700] [--view iso]

From the manifest's "steps": [{"title", "text", "parts": [...], "hardware": ["4 x M3 x 8 screw"], "tools": ["2 mm hex key"]}].
For each step, two pictures drawn from the exported meshes: the step's parts in their own colours, pulled out
along their "explode" direction, over what has been built so far in grey; then the same with the parts in
place. Parts of later steps are left out. A step with no parts (wiring, a check) gets text only.

Writes out/guide/ASSEMBLY.md, assembly.html (printable) and img/. Pictures show the model at rest.
"""
import html
import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

from .check import _libs, pose_of, world_matrices
from .export import export
from .project import Project, args
from .render import VIEWS
from .scene import shoot


def _mute(color, k=0.72, to=(0xcc, 0xd0, 0xd6)):
    try:
        c = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    except (ValueError, TypeError, IndexError):
        return "#c4c8ce"
    return "#" + "".join(f"{round(a + (b - a) * k):02x}" for a, b in zip(c, to))


def guide(pr, size=(1000, 700), view="iso", log=print):
    np, trimesh, _ = _libs()
    m = pr.resolved()
    steps = m.get("steps", [])
    if not steps:
        raise SystemExit('no "steps" in the manifest: add them first (explode skill)')
    out = pr.out / "guide"
    if out.exists():
        shutil.rmtree(out)
    (out / "img").mkdir(parents=True)
    mats = world_matrices(np, m, pose_of(m))
    by = {p["name"]: p for p in m["parts"]}
    first = {}
    for i, s in enumerate(steps):
        for n in s.get("parts", []):
            first.setdefault(n, i)
    unplaced = [n for n in by if n not in first]              # in no step: there from the start
    jobs, data = [], []
    for i, s in enumerate(steps):
        now = [n for n in s.get("parts", []) if first[n] == i]
        before = unplaced + [n for n, k in first.items() if k < i]
        row = {"n": i + 1, "title": s.get("title", f"Step {i + 1}"), "text": s.get("text", ""), "hardware": s.get("hardware", []),
               "tools": s.get("tools", []), "parts": [{"name": n, "label": by[n].get("label") or n, "id": by[n].get("id", ""),
                                                        "bought": by[n].get("kind") == "bought"} for n in now], "pictures": []}
        if now:
            def items(pull):
                its = [{"stl": pr.view / f"{n}.stl", "matrix": mats[n], "color": _mute(by[n].get("color", "#b8bcc4"))} for n in before]
                for n in now:
                    e = np.array(by[n].get("explode") or [0, 0, 0], float) * pull
                    its.append({"stl": pr.view / f"{n}.stl", "matrix": mats[n] @ trimesh.transformations.translation_matrix(e),
                                "color": by[n].get("color", "#e0a23a")})
                return its
            moves = any(any(by[n].get("explode") or [0, 0, 0]) for n in now) and before
            if moves:
                jobs.append((items(1.0), out / "img" / f"step-{i + 1}-a.png"))
                row["pictures"].append(f"img/step-{i + 1}-a.png")
            jobs.append((items(0.0), out / "img" / f"step-{i + 1}-b.png"))
            row["pictures"].append(f"img/step-{i + 1}-b.png")
        data.append(row)
    jobs.append(([{"stl": pr.view / f"{n}.stl", "matrix": mats[n], "color": by[n].get("color", "#b8bcc4")} for n in by], out / "img" / "finished.png"))
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda j: shoot(pr, j[0], j[1], view=view, size=size), jobs))
    log(f"  {len(jobs)} picture(s)")
    name = m.get("name", "model")
    md = [f"# Assembly: {name}", "", m.get("description", ""), "", "![finished](img/finished.png)", ""]
    e = html.escape
    H = [f"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>{e(name)}: assembly</title><style>",
         "body{font:15px/1.5 system-ui,sans-serif;color:#1c1f24;max-width:900px;margin:24px auto;padding:0 16px}",
         "h1{margin:0 0 4px}h2{margin:30px 0 6px;border-bottom:2px solid #1c1f24;padding-bottom:3px}",
         ".pics{display:flex;gap:10px;flex-wrap:wrap}.pics img{flex:1 1 380px;min-width:0;max-width:100%;border:1px solid #d5d8dd;border-radius:6px}",
         ".need{color:#5d6570;font-size:13px;margin:4px 0}.hero{max-width:560px;width:100%}.step{break-inside:avoid}",
         f"</style></head><body><h1>{e(name)}: assembly</h1><div class='need'>{e(m.get('description', ''))}</div>",
         "<img class='hero' src='img/finished.png' alt='the finished model'>"]
    for r in data:
        who = ", ".join(p["label"] + (f" (marked {p['id']})" if p["id"] else "") for p in r["parts"])
        md += [f"## {r['n']}. {r['title']}", ""]
        H.append(f"<div class='step'><h2>{r['n']}. {e(r['title'])}</h2>")
        for label, value in (("Parts", who), ("Hardware", ", ".join(r["hardware"])), ("Tools", ", ".join(r["tools"]))):
            if value:
                md.append(f"- {label}: {value}")
                H.append(f"<div class='need'><b>{label}:</b> {e(value)}</div>")
        if r["text"]:
            md += ["", r["text"]]
            H.append(f"<p>{e(r['text'])}</p>")
        if r["pictures"]:
            md += ["", " ".join(f"![step {r['n']}]({p})" for p in r["pictures"])]
            H.append("<div class='pics'>" + "".join(f"<img src='{e(p)}' alt='step {r['n']}'>" for p in r["pictures"]) + "</div>")
        md.append("")
        H.append("</div>")
    H.append("</body></html>")
    (out / "ASSEMBLY.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    (out / "assembly.html").write_text("\n".join(H), encoding="utf-8", newline="\n")
    (out / "guide.json").write_text(json.dumps({"name": name, "steps": data}, indent=1), encoding="utf-8")
    if unplaced:
        log(f"  note: in no step, so shown from the start: {', '.join(unplaced)}")
    return data


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("--size", default="1000x700", help="picture size, WIDTHxHEIGHT")
    ap.add_argument("--view", default="iso", choices=sorted(VIEWS))
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        w, _, h = a.size.partition("x")
        export(pr, log=lambda s: None)
        d = guide(pr, (int(w), int(h)), a.view)
    except Exception as e:
        print(f"GUIDE FAILED\n{e}", file=sys.stderr)
        return 1
    print(f"out/guide/assembly.html and ASSEMBLY.md: {len(d)} step(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
