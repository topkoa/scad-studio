"""Text and SVG artwork: find fonts, and check artwork before it goes on a part.

    python -m studio.art fonts [word]                       fonts OpenSCAD can use, as font="..." strings
    python -m studio.art check art/logo.svg --width 30      what the SVG becomes at that size
    python -m studio.art check --text "Hello" --size 8 [--font "Family:style=Bold"]

`check` reports the size, how many separate islands there are, how much of the artwork is thinner than can be
printed (--min, default 0.8 mm: two passes of a 0.4 mm nozzle), and writes a picture to renders/ to look at.
For an SVG it also reads the file and warns about what OpenSCAD will do differently from a drawing program:
closed shapes are always filled, open paths are drawn at their stroke width, <text> and pictures are dropped.
For text it tells you when the font was not found (OpenSCAD silently uses another).

SVG paths are given from the model folder (art/logo.svg = model/art/logo.svg). Fonts in model/art/ count.
"""
import json
import re
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from . import locate
from .project import Project, args, subcommands
from .scadrun import ScadError, scad

FONT_FILES = (".ttf", ".otf", ".ttc")
NOWHERE = "No Such Font 9731"


# ---------- fonts ----------
def _names(data, offset):
    """(family, style) from one font's name table."""
    num = struct.unpack(">H", data[offset + 4:offset + 6])[0]
    for i in range(num):
        tag, _, off, length = struct.unpack(">4sIII", data[offset + 12 + 16 * i:offset + 28 + 16 * i])
        if tag != b"name":
            continue
        _, count, strings = struct.unpack(">HHH", data[off:off + 6])
        found = {}
        for j in range(count):
            pid, eid, lid, nid, ln, so = struct.unpack(">6H", data[off + 6 + 12 * j:off + 18 + 12 * j])
            if nid not in (1, 2):
                continue
            raw = data[off + strings + so:off + strings + so + ln]
            if pid == 3:                                    # Windows: UTF-16; prefer English
                found[(nid, 0 if lid == 0x409 else 1)] = raw.decode("utf-16-be", "replace")
            elif pid == 1 and eid == 0:
                found.setdefault((nid, 2), raw.decode("mac-roman", "replace"))
        pick = lambda nid: next((found[k] for k in sorted(found) if k[0] == nid), None)
        return pick(1), pick(2) or "Regular"
    return None, None


def font_names(path):
    """[(family, style)] in a .ttf / .otf / .ttc file; [] if it can't be read."""
    try:
        data = Path(path).read_bytes()
        if data[:4] == b"ttcf":
            n = struct.unpack(">I", data[8:12])[0]
            offsets = struct.unpack(f">{n}I", data[12:12 + 4 * n])
        else:
            offsets = [0]
        out = [_names(data, o) for o in offsets]
        return [(f, s) for f, s in out if f]
    except Exception:
        return []


def font_dirs():
    """Where OpenSCAD looks for fonts: its own bundled ones and the system's."""
    exe = locate.openscad().path
    dirs = [d / "fonts" for d in (exe.parent, exe.parent.parent / "share" / "openscad", exe.parent.parent / "Resources")]
    try:
        info = subprocess.run([str(exe), "--info"], capture_output=True, text=True, timeout=60)
        lines = ((info.stdout or "") + (info.stderr or "")).splitlines()
        for i, line in enumerate(lines):
            if line.strip().startswith("OpenSCAD font path"):
                for more in lines[i + 1:]:
                    if not more.startswith(" "):
                        break
                    dirs.append(Path(more.strip()))
    except (OSError, subprocess.TimeoutExpired):
        pass
    return [d for d in dirs if d.is_dir()]


def project_fonts(pr):
    return sorted(f for f in pr.model.rglob("*") if f.suffix.lower() in FONT_FILES)


def all_fonts(pr):
    """{(family, style): where} for project fonts ("project: art/x.ttf") and system fonts ("system")."""
    out = {}
    for d in font_dirs():
        for f in d.rglob("*"):
            if f.suffix.lower() in FONT_FILES:
                for name in font_names(f):
                    out.setdefault(name, "system")
    for f in project_fonts(pr):
        for name in font_names(f):
            out[name] = f"project: {f.relative_to(pr.model).as_posix()}"
    return out


def cmd_fonts(pr, word):
    fonts = all_fonts(pr)
    mine = {k: v for k, v in fonts.items() if v != "system"}
    if mine:
        print("Fonts in this project (add `use <file>` to the .scad file that draws the text):")
        for (fam, style), where in sorted(mine.items()):
            print(f'  font = "{fam}:style={style}"     use <{where.split(": ")[1]}>')
    shown = sorted(k for k, v in fonts.items() if v == "system" and (not word or word.lower() in f"{k[0]} {k[1]}".lower()))
    if not word:
        families = sorted({f for f, _ in shown})
        print(f"{len(families)} font families on this computer. Narrow it down: python -m studio.art fonts <word>")
        print("Always there, on every computer (they ship with OpenSCAD): Liberation Sans, Liberation Serif, Liberation Mono")
        print("A font from this computer only works here: to keep a design portable, copy the font file into model/art/ "
              "(if its licence allows) and `use` it.")
        return 0
    for fam, style in shown:
        print(f'  font = "{fam}:style={style}"')
    if not shown:
        print(f"no font matching {word!r}")
    return 0


# ---------- check ----------
SVG_NS = re.compile(r"^\{.*\}")


def svg_notes(path):
    """What OpenSCAD will do with this SVG that a drawing program would not."""
    notes = []
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as e:
        return [f"not a readable SVG: {e}"]
    count = {}
    outline_only = open_paths = white = 0
    for el in root.iter():
        tag = SVG_NS.sub("", el.tag)
        count[tag] = count.get(tag, 0) + 1
        style = el.get("style", "")
        fill = el.get("fill") or (re.search(r"fill\s*:\s*([^;]+)", style) or [None, None])[1]
        if tag in ("rect", "circle", "ellipse", "polygon", "path") and (fill or "").strip().lower() in ("#fff", "#ffffff", "white"):
            white += 1
        if tag in ("rect", "circle", "ellipse", "polygon") and (fill or "").strip() == "none":
            outline_only += 1
        if tag == "path":
            d = el.get("d", "")
            closed = "z" in d.lower()
            if closed and (fill or "").strip() == "none":
                outline_only += 1
            if not closed:
                open_paths += 1
        if tag in ("line", "polyline"):
            open_paths += 1
    if count.get("text"):
        notes.append(f"{count['text']} <text> element(s) will be DROPPED: convert text to paths in the drawing program "
                     "(Inkscape: Path > Object to Path), or draw the words with art_text2d instead")
    if count.get("image"):
        notes.append(f"{count['image']} embedded picture(s) will be DROPPED: only vector shapes import (trace the bitmap to paths first)")
    if outline_only:
        notes.append(f"{outline_only} outline-only shape(s) (fill none) will come out FILLED SOLID: OpenSCAD fills every closed shape. "
                     "For a line drawing, convert strokes to paths (Inkscape: Path > Stroke to Path)")
    if white:
        notes.append(f"{white} white shape(s): colours are ignored, so a white shape drawn on top to 'erase' does NOT cut a hole, "
                     "it is filled like the rest. Cut real holes (Inkscape: Path > Difference)")
    if open_paths:
        notes.append(f"{open_paths} open path(s) / line(s) are drawn at their stroke width: check that width is printable at the final size")
    for tag in ("use", "clipPath", "mask", "pattern", "filter"):
        if count.get(tag):
            notes.append(f"<{tag}> is used: OpenSCAD may ignore it. Flatten the drawing (ungroup, apply clips) and look at the picture")
    if not any(count.get(t) for t in ("path", "rect", "circle", "ellipse", "polygon", "polyline", "line")):
        notes.append("no vector shapes found in the file")
    return notes


def _measure(pr, body, stem, min_width, extra_use=()):
    """Export the 2D artwork `body` (OpenSCAD, using art.scad) and measure it. Returns a dict."""
    try:
        import trimesh
    except ImportError:
        raise SystemExit("studio.art check needs trimesh: pip install -r requirements.txt")
    work = pr.out / "art"
    work.mkdir(parents=True, exist_ok=True)
    head = f"use <{(pr.model / 'art.scad').as_posix()}>\n" + "".join(f"use <{Path(f).as_posix()}>\n" for f in extra_use)
    head += "$fa = 4; $fs = 0.2;\n"

    def volume(name, shape):
        src, dst = work / f"{name}.scad", work / f"{name}.stl"
        src.write_text(head + f"linear_extrude(1) {shape}\n", encoding="utf-8")
        r = scad(["--export-format", "binstl", "-o", dst, src], allow_empty=True)
        return None if r.empty else trimesh.load_mesh(dst, process=True)

    whole = volume(stem, body)
    if whole is None:
        raise ScadError("the artwork is empty: nothing was imported or drawn")
    h = min_width / 2
    kept = volume(stem + "_kept", f"offset(delta = {h}) offset(delta = -{h}) {body}")       # what survives: wide enough
    area = float(abs(whole.volume))
    kept_area = float(abs(kept.volume)) if kept is not None else 0.0
    (work / f"{stem}_pic.scad").write_text(head + f"color(\"#202020\") {body}\n", encoding="utf-8")
    pic = pr.root / "renders" / f"art-{stem}.png"
    pic.parent.mkdir(exist_ok=True)
    scad(["-o", pic, "--imgsize=900,600", "--viewall", "--autocenter", "--projection=o", "--camera=0,0,0,0,0,0,0",
          "--colorscheme=Tomorrow", work / f"{stem}_pic.scad"])
    size = [round(float(v), 2) for v in whole.extents[:2]]
    return {"size_mm": size, "area_mm2": round(area, 1), "islands": len(whole.split(only_watertight=False)),
            "too_thin_percent": round(max(0.0, 1 - kept_area / area) * 100, 1) if area else 0.0,
            "min_width_mm": min_width, "picture": pic.relative_to(pr.root).as_posix()}


def font_found(pr, font, extra_use):
    """True / False / None (can't tell): does OpenSCAD draw `font` rather than its fallback?"""
    family, _, rest = font.partition(":")
    family = family.strip()
    styles = {s.lower() for f, s in all_fonts(pr) if f.lower() == family.lower()}
    if styles:                                   # the family is in a font folder OpenSCAD reads
        want = re.search(r"style\s*=\s*([^:]+)", rest)
        return True if not want or want.group(1).strip().lower() in styles else "style"
    work = pr.out / "art"
    work.mkdir(parents=True, exist_ok=True)

    def shape(f, name):
        src, dst = work / f"{name}.scad", work / f"{name}.stl"
        src.write_text("".join(f"use <{Path(u).as_posix()}>\n" for u in extra_use)
                       + f'linear_extrude(1) text("Hamburgefonstiv 0123", size = 10, font = {json.dumps(f)});\n', encoding="utf-8")
        scad(["--export-format", "binstl", "-o", dst, src])
        return dst.read_bytes()
    # Not in any folder we can read. Compare with a name that certainly doesn't exist, asked for in the same style
    # (the fallback is chosen to match the style): drawn the same = missing; different = it came from somewhere.
    differs = shape(font, "font_asked") != shape(NOWHERE + (":" + rest if rest else ""), "font_fallback")
    return None if differs else False


def cmd_check(pr, a):
    extra_use = project_fonts(pr)
    notes = []
    if a.text is not None:
        font = a.font or "Liberation Sans:style=Bold"
        found = font_found(pr, font, extra_use)
        word = font.split(":")[0].split()[0]
        if found is False:
            notes.append(f'FONT NOT FOUND: "{font}". OpenSCAD would silently use another font. '
                         f"Find the exact name with: python -m studio.art fonts {word}")
        elif found == "style":
            notes.append(f'FONT NOT FOUND in that style: "{font}". The family exists; see its styles with: python -m studio.art fonts {word}')
        elif found is None:
            notes.append(f'can\'t confirm the font "{font}": it is not in a font folder this tool can read. Look at the picture to see what was drawn')
        body = f"art_text2d({json.dumps(a.text)}, size = {a.size}, font = {json.dumps(font)});"
        stem = "text-" + (re.sub(r"[^a-z0-9]+", "-", a.text.lower()).strip("-")[:24] or "x")
    else:
        if not a.svg:
            raise SystemExit("give an SVG file (from the model folder, e.g. art/logo.svg) or --text")
        f = (pr.model / a.svg) if (pr.model / a.svg).exists() else Path(a.svg).resolve()
        if not f.exists():
            raise SystemExit(f"no such file: {a.svg} (looked in {pr.model})")
        try:
            rel = f.resolve().relative_to(pr.model.resolve()).as_posix()
        except ValueError:
            raise SystemExit(f"{f} is outside the model folder: copy it to model/art/ so the design carries its artwork")
        notes += svg_notes(f)
        dims = ", ".join(([f"width = {a.width}"] if a.width else []) + ([f"height = {a.height}"] if a.height else []))
        body = f"art_svg2d({json.dumps(rel)}{', ' + dims if dims else ''});"
        stem = f.stem
    try:
        r = _measure(pr, body, stem, a.min, extra_use)
    except ScadError as e:
        print(f"ARTWORK FAILED\n{e}", file=sys.stderr)
        for n in notes:
            print(f"note: {n}")
        return 1
    print(f"size {r['size_mm'][0]} x {r['size_mm'][1]} mm, {r['islands']} island(s), area {r['area_mm2']} mm^2")
    if r["too_thin_percent"] >= 1:
        notes.append(f"{r['too_thin_percent']}% of the artwork is thinner than {a.min} mm and may not print: make it bigger, "
                     "use a bolder font / thicker strokes, or simplify")
    if r["islands"] > 1:
        print(f"  {r['islands']} separate islands: fine raised, cut or as an inlay printed with its part; as a loose part they would fall apart")
    for n in notes:
        print(f"note: {n}")
    print(f"picture: {r['picture']}  (look at it: it is what OpenSCAD will use)")
    print(f"use it:  {body.rstrip(';')}")
    return 1 if any(n.startswith("FONT NOT FOUND") for n in notes) else 0


def main():
    ap = args(__doc__.split("\n")[0])
    sub = subcommands(ap, dest="cmd", required=True)
    f = sub.add_parser("fonts", help="list fonts OpenSCAD can use")
    f.add_argument("word", nargs="?", help="only fonts whose name contains this")
    c = sub.add_parser("check", help="check an SVG or a piece of text at its final size")
    c.add_argument("svg", nargs="?", help="SVG file, path from the model folder (art/logo.svg)")
    c.add_argument("--text", help="check this text instead of an SVG")
    c.add_argument("--font", help='font for --text, e.g. "Liberation Sans:style=Bold"')
    c.add_argument("--size", type=float, default=8, help="text size in mm (about the height of a capital letter; default 8)")
    c.add_argument("--width", type=float, default=0, help="SVG: final width in mm")
    c.add_argument("--height", type=float, default=0, help="SVG: final height in mm")
    c.add_argument("--min", type=float, default=0.8, help="thinnest printable feature in mm (default 0.8)")
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        return cmd_fonts(pr, a.word) if a.cmd == "fonts" else cmd_check(pr, a)
    except ScadError as e:
        print(f"FAILED\n{e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
