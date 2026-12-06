"""Check that this machine can run the workflow.

    python -m studio.doctor [--project DIR]
"""
import importlib.util
import sys

from . import locate
from .project import ManifestError, Project, args


def main():
    a = args(__doc__.split("\n")[0]).parse_args()
    bad = 0

    def row(ok, what, note=""):
        nonlocal bad
        bad += ok is False
        print(f"[{'ok' if ok else 'warn' if ok is None else 'FAIL'}] {what}{': ' + note if note else ''}")

    row(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}", "" if sys.version_info >= (3, 10) else "3.10 or later needed")
    found = locate.find_all()
    if not found:
        row(False, "OpenSCAD", "not found. Install the development snapshot from https://openscad.org/downloads.html, "
                               'or set OPENSCAD, or write {"openscad": "<path>"} to studio.local.json')
    else:
        exe = locate.openscad()
        row(True if exe.manifold else None, f"OpenSCAD {exe.version}", str(exe.path) + ("" if exe.manifold else
            "  (old release without the Manifold backend: works, but exports are far slower; install a 2024+ snapshot)"))
        for other in found:
            if other.path != exe.path:
                print(f"       also found: {other.version} {other.path}")
    missing = [p for p in ("numpy", "trimesh", "manifold3d", "scipy") if importlib.util.find_spec(p) is None]
    row(None if missing else True, "Python packages for check / print_prep",
        f"missing {', '.join(missing)}: pip install -r requirements.txt (the viewer works without them)" if missing else "numpy, trimesh, manifold3d, scipy")
    if importlib.util.find_spec("PIL") is None:
        print("[  ] Pillow (optional): not installed. Only python -m studio.showcase uses it, to join its frames into a GIF: pip install pillow")
    try:
        m = Project(a.project).manifest()
        row(True, "model/studio.json", f"{m.get('name', '?')}: {len(m['parts'])} part(s), {len(m.get('joints', {}))} joint(s)"
            + (", control software" if m.get("control") else ""))
    except ManifestError as e:
        row(False, "model/studio.json", str(e))
    print("ready" if not bad else "not ready: fix the FAIL rows above")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
