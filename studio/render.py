"""Render PNG pictures of the model with OpenSCAD, so Claude (or anyone) can look at it without the viewer.

    python -m studio.render                          # the assembly: iso, front, right, top -> renders/
    python -m studio.render --part lid --views iso   # one part, one view
    python -m studio.render --set lid_open=70        # pose it: joint ids are OpenSCAD variables
    python -m studio.render --full                   # real geometry (slower) instead of the quick preview

Colours come from color() calls in the .scad file's assembly branch. Front is -Y.
"""
import json
import sys

from .project import Project, args
from .scadrun import scad

VIEWS = {            # name: (rot_x, rot_y, rot_z, projection)
    "iso": (60, 0, 30, "p"), "front": (90, 0, 0, "o"), "right": (90, 0, 90, "o"), "top": (0, 0, 0, "o"),
    "back": (90, 0, 180, "o"), "left": (90, 0, 270, "o"), "bottom": (180, 0, 0, "o"), "iso_back": (60, 0, 210, "p"),
}


def render(pr, part=None, views=("iso", "front", "right", "top"), sets=None, full=False, size=(1024, 768), log=print):
    m = pr.manifest()
    part = part or m.get("assembly", "assembly")
    out = pr.root / "renders"
    out.mkdir(exist_ok=True)
    defs = ["-D", f'{m.get("selector", "part")}={json.dumps(part)}']
    for k, v in {**m.get("defines", {}), **(sets or {})}.items():
        defs += ["-D", f"{k}={json.dumps(v)}"]
    made = []
    for v in views:
        rx, ry, rz, proj = VIEWS[v]
        dst = out / f"{part}-{v}.png"
        scad(["-o", dst, f"--imgsize={size[0]},{size[1]}", "--viewall", "--autocenter", "--colorscheme=Tomorrow",
              f"--projection={proj}", f"--camera=0,0,0,{rx},{ry},{rz},0", *(["--render"] if full else []),
              *(["--view=axes,scales"] if proj == "o" else []), *defs, pr.source(m)])
        made.append(dst)
        log(str(dst.relative_to(pr.root).as_posix()))
    return made


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("--part", help="part to draw (default: the whole assembly)")
    ap.add_argument("--views", default="iso,front,right,top", help=f"comma-separated: {', '.join(VIEWS)}")
    ap.add_argument("--set", action="append", default=[], metavar="NAME=VALUE", help="set an OpenSCAD variable, e.g. a joint")
    ap.add_argument("--full", action="store_true", help="full render instead of preview")
    a = ap.parse_args()
    sets = {}
    for s in a.set:
        k, _, v = s.partition("=")
        try:
            sets[k] = json.loads(v)
        except ValueError:
            sets[k] = v
    views = [v.strip() for v in a.views.split(",") if v.strip()]
    bad = [v for v in views if v not in VIEWS]
    if bad:
        ap.error(f"unknown view(s) {bad}: choose from {', '.join(VIEWS)}")
    try:
        render(Project(a.project), a.part, views, sets, a.full)
    except Exception as e:
        print(f"RENDER FAILED\n{e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
