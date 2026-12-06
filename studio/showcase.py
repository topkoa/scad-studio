"""Make a short animation of the model to show people: a turntable, a joint moving, or the model coming apart.

    python -m studio.showcase                         # turntable: the model turns once
    python -m studio.showcase --joint lid_open        # the camera stays, the joint goes from one end to the other and back
    python -m studio.showcase --joint lid_open --turn # both at once
    python -m studio.showcase --explode               # the parts pull apart along their explode directions and return
    python -m studio.showcase --frames 48 --size 800x600 --seconds 4 --elevation 60

Frames are drawn from the exported meshes (part colours from the manifest) into out/showcase/frames/, with one
fixed camera, so nothing jumps. If the Pillow package is installed (pip install pillow) they are also joined
into out/showcase/<name>.gif; without it you get the frames and a note.
"""
import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

from .check import _libs, pose_of, world_matrices
from .export import export
from .project import Project, args, size
from .scene import shoot


def camera_axes(np, angles):
    """Right, up and towards-the-camera, as OpenSCAD's --camera=...,rx,ry,rz turns them (rows of the result)."""
    rx, ry, rz = np.radians(angles)
    X = np.array([[1, 0, 0], [0, np.cos(rx), -np.sin(rx)], [0, np.sin(rx), np.cos(rx)]])
    Y = np.array([[np.cos(ry), 0, np.sin(ry)], [0, 1, 0], [-np.sin(ry), 0, np.cos(ry)]])
    Z = np.array([[np.cos(rz), -np.sin(rz), 0], [np.sin(rz), np.cos(rz), 0], [0, 0, 1]])
    return (Z @ Y @ X).T


def frame_all(shots, size, fixed, fill=0.9, view_deg=22.5):
    """One look-at point and one distance that keep every point of every frame in the picture, filling `fill`
    of it. shots: [((rx, ry, rz), points)]. OpenSCAD's camera sees view_deg top to bottom. With a camera that
    does not turn (`fixed`) the look-at point is moved so the picture is centred on what moves through it."""
    import numpy as np
    allp = np.vstack([q for _, q in shots])
    centre = (allp.min(0) + allp.max(0)) / 2
    if fixed:
        axes = camera_axes(np, shots[0][0])
        seen = (allp - centre) @ axes.T
        centre = centre + ((seen[:, :2].min(0) + seen[:, :2].max(0)) / 2) @ axes[:2]
    half = np.tan(np.radians(view_deg / 2)) * fill
    distance = 1.0
    for angles, q in shots:
        seen = (q - centre) @ camera_axes(np, angles).T        # x right, y up, z towards the camera
        distance = max(distance, float((seen[:, 2] + np.abs(seen[:, 1]) / half).max()),
                       float((seen[:, 2] + np.abs(seen[:, 0]) / (half * size[0] / size[1])).max()))
    return centre, distance


def showcase(pr, joint=None, turn=None, explode=False, frames=36, size=(720, 540), seconds=4.0, elevation=60.0, log=print):
    np, trimesh, _ = _libs()
    m = pr.resolved()
    jdefs = m.get("joints", {})
    if joint and joint not in jdefs:
        raise SystemExit(f"no joint {joint!r}. Joints: {', '.join(jdefs) or 'none'}")
    turn = turn if turn is not None else not (joint or explode)
    by = {p["name"]: p for p in m["parts"]}
    meshes = {n: trimesh.load_mesh(pr.view / f"{n}.stl", process=False) for n in by}
    outer = {}                                                  # the corners that can reach the edge of the picture
    for n, t in meshes.items():
        try:
            outer[n] = np.asarray(t.convex_hull.vertices)
        except Exception:
            b = t.bounds
            outer[n] = np.array([[x, y, z] for x in b[:, 0] for y in b[:, 1] for z in b[:, 2]])
    plan, pts = [], []
    for i in range(frames):
        t = i / frames
        swing = 0.5 - 0.5 * np.cos(2 * np.pi * t)                # 0 -> 1 -> 0, easing at both ends
        pose = {joint: jdefs[joint]["min"] + (jdefs[joint]["max"] - jdefs[joint]["min"]) * swing} if joint else {}
        mats = world_matrices(np, m, pose_of(m, pose))
        items = []
        for n, p in by.items():
            mat = mats[n]
            if explode:
                mat = mat @ trimesh.transformations.translation_matrix(np.array(p.get("explode") or [0, 0, 0], float) * swing)
            items.append({"stl": pr.view / f"{n}.stl", "matrix": mat, "color": p.get("color", "#b8bcc4")})
            pts.append((i, trimesh.transform_points(outer[n], mat)))
        plan.append((items, (elevation, 0, 30 + (360 * t if turn else 0))))
    centre, distance = frame_all([(plan[i][1], q) for i, q in pts], size, fixed=not turn)
    out = pr.out / "showcase"
    if out.exists():
        shutil.rmtree(out)
    (out / "frames").mkdir(parents=True)
    files = [out / "frames" / f"frame-{i:03d}.png" for i in range(frames)]
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda j: shoot(pr, j[0][0], j[1], size=size, look_at=centre, distance=distance, angles=j[0][1]), zip(plan, files)))
    log(f"  {frames} frame(s) in out/showcase/frames/")
    gif = None
    try:
        from PIL import Image
        imgs = [Image.open(f).convert("RGB") for f in files]
        pal = imgs[0].quantize(colors=200, method=Image.Quantize.MEDIANCUT)
        gif = out / f"{m.get('name', 'model')}.gif"
        seq = [im.quantize(palette=pal, dither=Image.Dither.NONE) for im in imgs]
        seq[0].save(gif, save_all=True, append_images=seq[1:], duration=max(int(1000 * seconds / frames), 20), loop=0, optimize=False)
        log(f"  {gif.relative_to(pr.root).as_posix()}: {gif.stat().st_size // 1024} kB, {seconds:g} s a loop")
    except ImportError:
        log("  no GIF: the Pillow package is not installed (pip install pillow). The frames are there to use as they are.")
    (out / "showcase.json").write_text(json.dumps({"frames": frames, "joint": joint, "turn": bool(turn), "explode": explode,
                                                   "gif": gif.name if gif else None}, indent=1), encoding="utf-8")
    return files, gif


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("--joint", help="sweep this joint from its min to its max and back")
    ap.add_argument("--turn", action="store_true", default=None, help="turn the model once (the default when nothing else moves)")
    ap.add_argument("--explode", action="store_true", help="pull the parts apart and put them back")
    ap.add_argument("--frames", type=int, default=36)
    ap.add_argument("--size", default="720x540", help="WIDTHxHEIGHT")
    ap.add_argument("--seconds", type=float, default=4, help="length of one loop of the GIF")
    ap.add_argument("--elevation", type=float, default=60, help="camera tilt: 90 looks from the side, 0 from above (default 60)")
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        wh = size(a.size)
        export(pr, log=lambda s: None)
        showcase(pr, a.joint, a.turn, a.explode, max(a.frames, 2), wh, a.seconds, a.elevation)
    except Exception as e:
        print(f"SHOWCASE FAILED\n{e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
