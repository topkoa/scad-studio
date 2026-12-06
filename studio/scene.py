"""Pictures of the exported meshes, posed and coloured, drawn by OpenSCAD.

studio.render draws the model's own assembly. This draws the exported STLs instead, each with its own matrix,
colour and opacity, so a tool can show things the model's .scad file knows nothing about: an overlap in red,
one assembly step pulled apart, a turntable.

    from studio.scene import shoot
    shoot(pr, [{"stl": path, "matrix": 4x4 or None, "color": "#d8b26e", "alpha": 1.0}], dst, view="iso")

Solid items are drawn before see-through ones (OpenSCAD's preview needs that order).
"""
import os
import re

from .render import VIEWS
from .scadrun import ScadError, scad


def _matrix(mat):
    rows = [[float(v) for v in row] for row in mat]
    return "[" + ", ".join("[" + ", ".join(f"{v:.6g}" for v in r) + "]" for r in rows[:4]) + "]"


_MESHES = {}


def _polyhedron(stl):
    """The mesh as OpenSCAD text. Written into the scene itself instead of import("file.stl"): OpenSCAD keys its
    geometry cache on the import's path as it rewrites it, and on Windows that can come out the same for
    different files (a drive letter in another case is enough), so that every import shows one mesh. Geometry
    written out in full cannot be mixed up."""
    import numpy as np
    import trimesh
    key = (str(stl), os.path.getmtime(stl))
    if key not in _MESHES:
        t = trimesh.load_mesh(stl, process=True)
        pts = ",".join("[%.4f,%.4f,%.4f]" % tuple(v) for v in np.asarray(t.vertices))
        faces = ",".join("[%d,%d,%d]" % (f[0], f[2], f[1]) for f in np.asarray(t.faces))      # OpenSCAD wants faces clockwise from outside
        _MESHES[key] = f"polyhedron([{pts}], [{faces}], convexity = 6);"
    return _MESHES[key]


def scene_scad(items):
    """OpenSCAD source that draws each item's mesh with its matrix, colour and opacity."""
    lines = []
    for it in sorted(items, key=lambda i: i.get("alpha", 1) < 1):
        s = _polyhedron(it["stl"])
        if it.get("matrix") is not None:
            s = f"multmatrix({_matrix(it['matrix'])}) {s}"
        lines.append(f'color("{it.get("color", "#b8bcc4")}", {it.get("alpha", 1):g}) {s}')
    return "\n".join(lines) + "\n"


def shoot(pr, items, dst, view="iso", size=(1024, 768), look_at=None, distance=None, angles=None, axes=False):
    """Write one PNG. Without look_at the whole scene is framed; with it, the camera looks at that point from
    `distance` mm. `angles` (rot_x, rot_y, rot_z) overrides the named view's direction."""
    rx, ry, rz, proj = VIEWS[view]
    if angles:
        rx, ry, rz = angles
    work = pr.out / "scene"
    work.mkdir(parents=True, exist_ok=True)
    src = work / f"{dst.stem}.scad"
    src.write_text(scene_scad(items), encoding="utf-8")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if look_at is None:
        cam = [f"--camera=0,0,0,{rx},{ry},{rz},0", "--viewall", "--autocenter"]
    else:
        x, y, z = (float(v) for v in look_at)
        cam = [f"--camera={x:.3f},{y:.3f},{z:.3f},{rx},{ry},{rz},{float(distance or 200):.1f}"]
    distinct = len({str(it["stl"]) for it in items})
    for attempt in range(3):
        r = scad(["-o", dst, f"--imgsize={size[0]},{size[1]}", "--colorscheme=Tomorrow", f"--projection={proj}", *cam,
                  *(["--view=axes,scales"] if axes else []), src])
        # OpenSCAD says how many different meshes it built: fewer than were drawn means the picture is wrong.
        found = re.search(r"Geometries in cache: (\d+)", r.log)
        if not found or int(found.group(1)) >= distinct:
            return dst
    dst.unlink(missing_ok=True)
    raise ScadError(f"OpenSCAD loaded {found.group(1)} mesh(es) where the picture {dst.name} has {distinct}: not trusted, not kept")
