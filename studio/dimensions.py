"""The model's named dimensions: the plain numbers at the top of model/spec.scad, read and changed in place.

    python -m studio.dimensions                     # list them
    python -m studio.dimensions set wall 2.4        # change one (a vector's entry: set box[2] 35)
    python -m studio.dimensions --changed           # what the user changed with the viewer's sliders, not yet seen

The viewer shows them as sliders ("Dimensions"): moving one rewrites the number in the file, and the model
rebuilds as it does after any edit. Only literal numbers count, alone or in a vector: `wall = 2;`,
`box = [80, 50, 30];`. A dimension worked out from others (`inner = box.x - 2 * wall;`) follows them and is not
listed. The file is model/spec.scad; in a model without one, the top-level numbers of the manifest's source file
(the part selector and the joint variables are left out).

A comment in OpenSCAD's customizer form sets a slider's range: `wall = 2;  // [1:0.2:4] wall thickness`
(min:max or min:step:max). Without one the range is a guess around the value.

Changes made from the viewer are noted in out/feedback/dimensions.json; the hook that lists new marks tells
Claude about them once. Standard library only: the viewer server and the hook use this.
"""
import json
import math
import os
import re
import sys
import time
from pathlib import Path

NUM = r"-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
LINE = re.compile(rf"^(?P<name>[A-Za-z_]\w*)(?P<eq>[ \t]*=[ \t]*)(?P<val>{NUM}|\[[ \t]*{NUM}(?:[ \t]*,[ \t]*{NUM})*[ \t]*\])(?P<end>[ \t]*;)(?P<rest>[^\r\n]*)", re.M)
RANGE = re.compile(rf"^\s*//\s*\[\s*({NUM})\s*:\s*({NUM})\s*(?::\s*({NUM})\s*)?\]\s*(.*)$")
LIMIT = 1e6


def source(root):
    """The file the dimensions are in, and the names in it that are not dimensions."""
    root = Path(root)
    spec = root / "model" / "spec.scad"
    if spec.exists():
        return spec, set()
    try:
        m = json.loads((root / "model" / "studio.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, set()
    given = m.get("source", "model/parts.scad") if isinstance(m, dict) else None
    if not isinstance(given, str):
        return None, set()
    f = (root.resolve() / given).resolve()
    if not f.is_relative_to(root.resolve()):                # never read, and above all never write, outside the project
        return None, set()
    skip = {m.get("selector", "part"), *m.get("joints", {}), *(a.get("id") for a in m.get("actuators", [])), *m.get("defines", {})}
    return (f if f.exists() else None), skip


def _slider(v, hint):
    if hint:
        lo, hi, step = hint
        return lo, hi, step
    whole = float(v).is_integer()
    if v == 0:
        return -10, 10, 0.5
    lo, hi = sorted((v / 4, v * 2.5))
    step = (1 if abs(v) >= 20 else 0.5) if whole else (0.1 if abs(v) >= 1 else 0.01)
    r = lambda x: round(round(x / step) * step, 6)
    return r(lo), r(hi), step


def read(root):
    """[{id, name, index, value, min, max, step, note, line}]: one row per number, a vector's entries as name[i]."""
    f, skip = source(root)
    if f is None:
        return []
    text = f.read_text(encoding="utf-8")
    found = [m for m in LINE.finditer(text) if m["name"] not in skip]
    seen = {}
    for m in found:
        seen[m["name"]] = seen.get(m["name"], 0) + 1
    rows = []
    for m in found:
        if seen[m["name"]] > 1:                             # assigned twice: OpenSCAD takes the last, a reader takes the first
            continue
        rest, hint = m["rest"], None
        r = RANGE.match(rest)
        if r:
            a, b, c = float(r[1]), float(r[2]), r[3]
            hint = (a, b, 0) if c is None else (a, float(c), b)
            if hint[2] <= 0:
                hint = (hint[0], hint[1], (hint[1] - hint[0]) / 100 or 1)
            rest = "// " + r[4]
        note = rest.strip()[2:].strip() if rest.strip().startswith("//") else ""
        nums = re.findall(NUM, m["val"])
        vector = m["val"].startswith("[")
        for i, n in enumerate(nums):
            v = float(n)
            lo, hi, step = _slider(v, hint)
            rows.append({"id": f"{m['name']}[{i}]" if vector else m["name"], "name": m["name"], "index": i if vector else None,
                         "value": v, "min": min(lo, v), "max": max(hi, v), "step": step, "note": note[:200],
                         "line": text.count("\n", 0, m.start()) + 1})
    return rows


def _number(v):
    s = format(v, ".6g")
    return s if "e" not in s else format(v, "f").rstrip("0").rstrip(".")


def change(root, ident, value):
    """Write a new number for one dimension (its id, as read() gives it). Returns (file, old, new). The id must
    be one read() lists: nothing else in the file can be reached."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or abs(value) > LIMIT:
        raise ValueError("the value must be a number")
    row = next((r for r in read(root) if r["id"] == ident), None)
    if row is None:
        raise ValueError(f"no dimension called {str(ident)[:60]!r}")
    f, _ = source(root)
    with open(f, encoding="utf-8", newline="") as h:        # keep the file's own line endings
        text = h.read()
    m = next(m for m in LINE.finditer(text) if m["name"] == row["name"])
    spans = [(n.start(), n.end()) for n in re.finditer(NUM, m["val"])]
    a, b = spans[row["index"] or 0]
    at = m.start("val")
    new = _number(float(value))
    text = text[:at + a] + new + text[at + b:]
    tmp = f.with_name(f.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as h:
        h.write(text)
    os.replace(tmp, f)
    return f, row["value"], float(new)


# ---------- what the user changed from the viewer, for Claude ----------
def _log(root):
    return Path(root) / "out" / "feedback" / "dimensions.json"


def note(root, ident, old, new):
    """Remember a change made from the viewer. Several moves of one slider are one change, from where it started."""
    p = _log(root)
    try:
        rows = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        rows = []
    last = next((r for r in rows if r["id"] == ident and not r.get("told")), None)
    if last:
        last.update(to=new, when=time.strftime("%Y-%m-%d %H:%M:%S"))
        if last["from"] == new:
            rows.remove(last)
    elif old != new:
        rows.append({"id": ident, "from": old, "to": new, "when": time.strftime("%Y-%m-%d %H:%M:%S")})
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(rows[-200:], indent=1), encoding="utf-8")
    os.replace(tmp, p)


def changed(root, tell=False):
    """Changes not yet told to Claude; with tell, they count as told from now on."""
    p = _log(root)
    try:
        rows = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    new = [dict(r) for r in rows if not r.get("told")]
    if tell and new:
        for r in rows:
            r["told"] = True
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps(rows, indent=1), encoding="utf-8")
        os.replace(tmp, p)
    return new


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    root = Path.cwd()
    if "--project" in argv:
        i = argv.index("--project")
        root = Path(argv[i + 1]).resolve()
        argv = argv[:i] + argv[i + 2:]
    if argv[:1] == ["set"]:
        if len(argv) != 3:
            print("usage: python -m studio.dimensions set NAME VALUE", file=sys.stderr)
            return 2
        try:
            f, old, new = change(root, argv[1], float(argv[2]))
        except ValueError as e:
            print(e, file=sys.stderr)
            return 1
        print(f"{argv[1]}: {old:g} -> {new:g} ({f.relative_to(root).as_posix()})")
        return 0
    if argv[:1] == ["--changed"]:
        rows = changed(root)
        for r in rows:
            print(f"{r['id']}: {r['from']:g} -> {r['to']:g} ({r['when']})")
        if not rows:
            print("nothing changed from the viewer since Claude was last told")
        return 0
    f, _ = source(root)
    rows = read(root)
    if not rows:
        print("no dimensions found" + ("" if f else ": no model/spec.scad and no source file"))
        return 0
    print(f"{f.relative_to(root).as_posix()}:")
    for r in rows:
        print(f"  {r['id']:<22} {r['value']:<10g} slider {r['min']:g}..{r['max']:g} step {r['step']:g}" + (f"   {r['note']}" if r["note"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
