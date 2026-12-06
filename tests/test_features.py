"""viewer/features.js: what a click on a mesh is on (a flat face, a hole, a cylinder, a rounded edge, an edge).

It is JavaScript, so these run it with node on solids made here; without node they are skipped."""
import json
import shutil
import subprocess

import pytest

from conftest import REPO

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(not NODE, reason="node not found")


def ask(tmp_path, solid, *spots):
    """The feature at each spot: (point on the surface, direction the surface faces there[, tol])."""
    import numpy as np
    mesh = solid.to_mesh()
    v, f = np.asarray(mesh.vert_properties, float)[:, :3], np.asarray(mesh.tri_verts)
    tri = v[f]
    normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    asks = []
    for point, facing, *tol in spots:
        p = np.array(point, float)
        # the triangle that holds the point: it faces that way, the point is in its plane and inside its corners
        ok = (normal @ np.array(facing, float) > 0.9) & (np.abs(np.einsum("ij,ij->i", p - tri[:, 0], normal)) < 1e-3)
        inside = np.ones(len(f), bool)
        for i in range(3):
            edge, to = tri[:, (i + 1) % 3] - tri[:, i], p - tri[:, i]
            inside &= np.einsum("ij,ij->i", np.cross(edge, to), normal) > -1e-6
        hits = np.flatnonzero(ok & inside)
        assert len(hits), f"no triangle at {point}"
        asks.append({"tri": int(hits[0]), "point": list(point), "tol": tol[0] if tol else 0})
    lib = tmp_path / "features.mjs"
    shutil.copyfile(REPO / "viewer" / "features.js", lib)
    job = tmp_path / "job.json"
    job.write_text(json.dumps({"positions": tri.reshape(-1).tolist(), "asks": asks}), encoding="utf-8")
    r = subprocess.run([NODE, str(REPO / "tests" / "js" / "features_run.mjs"), str(lib), str(job)], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout)


@pytest.fixture(scope="module")
def M():
    return pytest.importorskip("manifold3d").Manifold


def plate(M):
    """A 40 x 30 x 10 plate (corner at the origin) with a 6 mm hole down through it at (10, 10), a 2.5 mm deep
    pocket 8 wide at (30, 20), and a peg 5 across and 7 tall standing on top at (30, 8)."""
    hole = M.cylinder(12, 3, 3, 48).translate([10, 10, -1])
    pocket = M.cylinder(3.5, 4, 4, 64).translate([30, 20, 7.5])
    peg = M.cylinder(7, 2.5, 2.5, 40).translate([30, 8, 10])
    return M.cube([40, 30, 10]) - hole - pocket + peg


def test_a_flat_face_says_which_side_and_how_big(tmp_path, M):
    top, front, floor = ask(tmp_path, plate(M), ([20, 25, 10], [0, 0, 1]), ([20, 0, 5], [0, -1, 0]), ([30, 20, 7.5], [0, 0, 1]))
    assert top["kind"] == "face" and top["side"] == "top" and top["min"][2] == 10 and top["max"][:2] == [40, 30]
    assert "top (+Z)" in top["text"] and "40 × 30" in top["text"]
    assert front["side"] == "front" and front["area_mm2"] == pytest.approx(400, abs=0.5)
    assert floor["side"] == "top" and floor["min"][2] == 7.5, "the floor of the pocket is its own face, not the top of the plate"
    assert floor["area_mm2"] == pytest.approx(3.14159 * 16, rel=0.01)


def test_a_hole_a_pocket_and_a_peg_are_told_apart_and_measured(tmp_path, M):
    hole, pocket, peg = ask(tmp_path, plate(M), ([13, 10, 5], [-1, 0, 0]), ([30, 24, 9], [0, -1, 0]), ([32.5, 8, 14], [1, 0, 0]))
    assert hole["kind"] == "hole" and hole["d_mm"] == pytest.approx(6, abs=0.02) and hole["length_mm"] == 10
    assert hole["axis"] == [0, 0, 1] and hole["centre"] == pytest.approx([10, 10, 5], abs=0.02) and hole["span_deg"] == 360
    assert hole["text"].startswith("hole Ø6, 10 long, axis Z")
    assert pocket["kind"] == "hole" and pocket["d_mm"] == pytest.approx(8, abs=0.02) and pocket["length_mm"] == 2.5
    assert peg["kind"] == "cylinder" and peg["d_mm"] == pytest.approx(5, abs=0.02) and peg["length_mm"] == 7
    assert peg["centre"] == pytest.approx([30, 8, 13.5], abs=0.02)


def test_a_rounded_corner_is_not_a_hole_and_the_flat_beside_it_is_still_flat(tmp_path, M):
    import math
    # a 30 x 20 x 8 block whose four upright corners are rounded with a 4 mm radius
    discs = [M.cylinder(8, 4, 4, 64).translate([x, y, 0]) for x in (4, 26) for y in (4, 16)]
    block = M.batch_hull(discs)
    k = math.sqrt(0.5)
    corner, side = ask(tmp_path, block, ([26 + 4 * math.cos(math.radians(45.0)), 16 + 4 * math.sin(math.radians(45.0)), 4], [k, k, 0]),
                       ([15, 0, 4], [0, -1, 0]))
    assert corner["kind"] == "round" and corner["inside"] is False and corner["d_mm"] == pytest.approx(8, abs=0.05)
    assert corner["span_deg"] == pytest.approx(90, abs=6) and corner["length_mm"] == 8 and "rounded edge R4" in corner["text"]
    assert corner["centre"] == pytest.approx([26, 16, 4], abs=0.05)
    assert side["kind"] == "face" and side["side"] == "front" and side["area_mm2"] == pytest.approx(22 * 8, abs=0.5)


def test_an_edge_is_picked_when_the_click_is_close_to_it(tmp_path, M):
    near, far, rim = ask(tmp_path, plate(M), ([20, 0.3, 10], [0, 0, 1], 0.5), ([20, 2, 10], [0, 0, 1], 0.5), ([10, 13.2, 10], [0, 0, 1], 0.5))
    assert near["kind"] == "edge" and near["shape"] == "straight" and near["length_mm"] == 40 and near["outside"] is True
    assert sorted([near["from"], near["to"]]) == [[0, 0, 10], [40, 0, 10]]
    assert "along X" in near["text"] and "top (+Z)" in near["text"] and "front (-Y)" in near["text"]
    assert far["kind"] == "face", "not near an edge: the face"
    assert rim["kind"] == "edge" and rim["shape"] == "circle" and rim["d_mm"] == pytest.approx(6, abs=0.03)
    assert rim["centre"] == pytest.approx([10, 10, 10], abs=0.02) and rim["axis"] in ([0, 0, 1], [0, 0, -1])


def test_a_cone_and_a_ball_are_curved_surfaces_not_faces_or_holes(tmp_path, M):
    cone = M.cylinder(10, 8, 3, 64)
    ball = M.sphere(10, 64)
    import numpy as np
    for solid in (cone, ball):
        mesh = solid.to_mesh()
        v, f = np.asarray(mesh.vert_properties, float)[:, :3], np.asarray(mesh.tri_verts)
        tri = v[f]
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        n /= np.linalg.norm(n, axis=1)[:, None]
        i = int(np.flatnonzero((np.abs(n[:, 2]) > 0.3) & (np.abs(n[:, 2]) < 0.8) & (n[:, 0] > 0.4))[0])          # a triangle on the side
        got, = ask(tmp_path, solid, (tri[i].mean(0).tolist(), n[i].tolist()))
        assert got["kind"] == "surface" and got["n_tris"] > 4, got


def test_the_hook_says_what_a_pin_is_on(tmp_path):
    """A pin carries the feature the viewer recognised; Claude reads it with the mark, without opening the file."""
    import sys
    fb = tmp_path / "out" / "feedback"
    fb.mkdir(parents=True)
    pin = {"n": 1, "kind": "point", "part": "base", "model_mm": [10, 10, 5], "note": "make this 4 mm",
           "feature": {"kind": "hole", "text": "hole Ø6, 10 long, axis Z", "d_mm": 6, "axis": [0, 0, 1], "centre": [10, 10, 5], "length_mm": 10}}
    face = lambda z: {"part": "base", "model_mm": [1, 2, z], "feature": {"kind": "face", "text": f"flat face, top (+Z), at z {z}"}}
    measured = {"n": 1, "distance_mm": 54.55, "from": face(30), "to": face(2), "between_features": "face to face", "between_features_mm": 28,
                "target": {"of": "between", "what": "face to face", "now_mm": 28, "want_mm": 25}}
    plain = {"n": 2, "distance_mm": 10, "from": {"part": "lid", "model_mm": [0, 0, 0]}, "to": {"part": "lid", "model_mm": [10, 0, 0]}, "note": "ok?"}
    (fb / "marks-20260101-120000.json").write_text(json.dumps({"received": "now", "pins": [pin, {"n": 2, "kind": "point", "part": "lid", "model_mm": [0, 0, 0]}],
                                                              "measurements": [measured, plain]}), encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "studio.pending_marks", "--project", str(tmp_path)], cwd=REPO, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0
    assert '1. base at [10, 10, 5] mm, on: hole Ø6, 10 long, axis Z: "make this 4 mm"' in r.stdout
    assert "2. lid at [0, 0, 0] mm:" in r.stdout, "a pin without a feature reads as before"
    # a measurement between two features says what they are, the size between them, and the size the user asked for
    assert ("M1. measured 54.55 mm from base at [1, 2, 30] (flat face, top (+Z), at z 30) to base at [1, 2, 2] (flat face, top (+Z), at z 2); "
            "face to face 28 mm; SHOULD BE 25 mm face to face (now 28)") in r.stdout
    assert 'M2. measured 10 mm from lid at [0, 0, 0] to lid at [10, 0, 0]: "ok?"' in r.stdout, "one without reads as before"
