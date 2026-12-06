"""Pictures of the exported meshes, posed and coloured, drawn by OpenSCAD.

studio.render draws the model's own assembly. This draws the exported STLs instead, each with its own matrix,
colour and opacity, so a tool can show things the model's .scad file knows nothing about: an overlap in red,
one assembly step pulled apart, a turntable.

    from studio.scene import shoot
    shoot(pr, [{"stl": path, "matrix": 4x4 or None, "color": "#d8b26e", "alpha": 1.0}], dst, view="iso")

Solid items are drawn before see-through ones (OpenSCAD's preview needs that order).
"""
import os

from .render import VIEWS
from .scadrun import scad


def _matrix(mat):
    rows = [[float(v) for v in row] for row in mat]
    return "[" + ", ".join("[" + ", ".join(f"{v:.6g}" for v in r) + "]" for r in rows[:4]) + "]"


def _path(stl, folder):
    # Relative to the scene file. OpenSCAD keys its geometry cache on the path as it rewrites it relative to
    # the document; an absolute path whose drive letter differs in case from its own comes out empty there,
    # and every import then shares one mesh.
    try:
        return os.path.relpath(stl, folder).replace(chr(92), "/")
    except ValueError:                                  # another drive
        return str(stl).replace(chr(92), "/")


def scene_scad(items, folder):
    """OpenSCAD source, for a file in `folder`, that imports each item's STL with its matrix, colour and opacity."""
    lines = []
    for it in sorted(items, key=lambda i: i.get("alpha", 1) < 1):
        s = f'import("{_path(it["stl"], folder)}", convexity = 6);'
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
    src.write_text(scene_scad(items, work), encoding="utf-8")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if look_at is None:
        cam = [f"--camera=0,0,0,{rx},{ry},{rz},0", "--viewall", "--autocenter"]
    else:
        x, y, z = (float(v) for v in look_at)
        cam = [f"--camera={x:.3f},{y:.3f},{z:.3f},{rx},{ry},{rz},{float(distance or 200):.1f}"]
    scad(["-o", dst, f"--imgsize={size[0]},{size[1]}", "--colorscheme=Tomorrow", f"--projection={proj}", *cam,
          *(["--view=axes,scales"] if axes else []), src])
    return dst
