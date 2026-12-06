"""Print plates: packing by real outline must use room a box round each piece would waste, and never put two
pieces closer than the gap."""
import itertools
import json

import pytest

from conftest import needs_openscad, tool

np = pytest.importorskip("numpy")
trimesh = pytest.importorskip("trimesh")
pytest.importorskip("scipy")

GAP = 6.0


def slab(x, y, w, h, t=3.0):
    return trimesh.creation.box(extents=[w, h, t], transform=trimesh.transformations.translation_matrix([x + w / 2, y + h / 2, t / 2]))


def piece(label, meshes):
    from studio.plates import shadow
    pts = shadow(np, meshes)
    w, h = pts.max(0) - pts.min(0)
    return {"label": label, "copy": 1, "pts": pts, "w": float(w), "h": float(h)}


def in_place(placed):
    """The points of every piece where the packing put it."""
    from studio.plates import quarter_turns
    out = []
    for it, x, y, k, _ in placed:
        turned = quarter_turns(np, it["pts"], k)
        out.append((it["label"], turned + (np.array([x, y]) - turned.min(0))))
    return out


def closest(a, b):
    from scipy.spatial import cKDTree
    return float(cKDTree(a).query(b)[0].min())


def pieces():
    ring = piece("ring", [slab(0, 0, 120, 15), slab(0, 105, 120, 15), slab(0, 0, 15, 120), slab(105, 0, 15, 120)])
    ell = piece("ell", [slab(0, 0, 100, 25), slab(0, 0, 25, 100)])
    return [ring, ell, piece("block", [slab(0, 0, 40, 40)]), piece("small", [slab(0, 0, 30, 30)])]


def test_a_piece_goes_inside_a_ring_and_in_the_crook_of_an_l():
    from studio.plates import nest, pack
    anything = lambda on_plate, it: True
    by_box, left = pack(pieces(), 170, 170, GAP, anything)
    assert not left and len(by_box) > 1, "a box round each piece cannot get these onto one plate"
    by_outline, left = nest(pieces(), 170, 170, GAP, anything)
    assert not left and len(by_outline) == 1, "by outline they share a plate"
    placed = in_place(by_outline[0])
    for (la, a), (lb, b) in itertools.combinations(placed, 2):
        assert closest(a, b) >= GAP - 0.5, f"{la} and {lb} are {closest(a, b):.2f} mm apart"
    for label, pts in placed:
        assert pts.min() >= -1e-6 and pts.max() <= 170 + 1e-6, f"{label} is off the bed"
    ring = dict(placed)["ring"]
    inside = [label for label, pts in placed if label != "ring" and (pts.min(0) > ring.min(0)).all() and (pts.max(0) < ring.max(0)).all()]
    assert inside, "nothing was put inside the ring"


def test_a_piece_too_big_for_the_bed_is_left_out_not_squeezed_in():
    from studio.plates import nest
    packed, left = nest([piece("long", [slab(0, 0, 200, 20)]), piece("small", [slab(0, 0, 30, 30)])], 170, 170, GAP, lambda on_plate, it: True)
    assert [it["label"] for it in left] == ["long"]
    assert [[it["label"] for it, *_ in plate] for plate in packed] == [["small"]]


def test_a_long_piece_is_turned_to_fit():
    from studio.plates import nest
    packed, left = nest([piece("long", [slab(0, 0, 160, 20)])], 100, 170, GAP, lambda on_plate, it: True)
    assert not left and packed[0][0][3] % 2 == 1, "160 mm only fits a 100 x 170 bed turned a quarter"


def test_the_shadow_keeps_a_hole_open_and_fills_the_solid():
    from scipy import ndimage
    from studio.plates import raster, shadow
    ring = raster(np, ndimage, shadow(np, [slab(0, 0, 60, 10), slab(0, 50, 60, 10), slab(0, 0, 10, 60), slab(50, 0, 10, 60)]), 1.0)
    assert ring.shape == (60, 60)
    assert ring[:10].all() and ring[:, :10].all(), "the solid part has pinholes"
    assert not ring[12:48, 12:48].any(), "the hole was filled in"


MODEL = """part = "assembly";
module frame() { difference() { cube([120, 120, 3]); translate([15, 15, -1]) cube([90, 90, 5]); } }
module block() { translate([40, 40, 10]) cube([30, 30, 3]); }
if (part == "frame") frame();
else if (part == "block") block();
else if (part == "assembly") { frame(); block(); }
else assert(false, str("unknown part: ", part));
"""


@needs_openscad
def test_the_tool_packs_by_outline_and_draws_it(tmp_path):
    (tmp_path / "model").mkdir()
    (tmp_path / "model" / "parts.scad").write_text(MODEL, encoding="utf-8")
    (tmp_path / "model" / "studio.json").write_text(json.dumps({
        "name": "nest", "units": "mm", "source": "model/parts.scad", "bed": [140, 140, 100],
        "parts": [{"name": "frame", "color": "#d8b26e"}, {"name": "block", "color": "#6ea8d8", "print": {"qty": 2}}]}), encoding="utf-8")
    plates = tmp_path / "out" / "print" / "plates"

    tool("plates", "--boxes", project=tmp_path).ok()
    by_box = json.loads((plates / "plates.json").read_text(encoding="utf-8"))
    assert by_box["packed_by"] == "box" and len(by_box["plates"]) == 2

    tool("plates", project=tmp_path).ok()
    plan = json.loads((plates / "plates.json").read_text(encoding="utf-8"))
    assert plan["packed_by"] == "outline" and len(plan["plates"]) == 1, "both blocks fit inside the frame"
    assert len(plan["plates"][0]["pieces"]) == 3
    assert "<path" in (plates / "plates.svg").read_text(encoding="utf-8"), "the drawing shows boxes, not outlines"
    whole = trimesh.load_mesh(plates / "plate-1" / "all.stl")
    bodies = whole.split(only_watertight=False)
    assert len(bodies) == 3
    for a, b in itertools.combinations(bodies, 2):                 # in the print file itself, nothing is closer than the gap
        assert closest(a.vertices[:, :2], b.vertices[:, :2]) >= GAP - 0.01
