"""Wall thickness: thin walls are found and measured, and corners, chamfers and lettering are not mistaken for them."""
import json

import pytest

from conftest import CAN_DRAW, edit, needs_openscad, template_model, tool

np = pytest.importorskip("numpy")
trimesh = pytest.importorskip("trimesh")
manifold3d = pytest.importorskip("manifold3d")


def measure(mesh, min_wall=0.8, **kw):
    from studio.walls import measure as m
    places, _, specks = m(np, trimesh, mesh, min_wall, **kw)
    return places, specks


def solid(mesh):
    return manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                               tri_verts=np.asarray(mesh.faces, np.uint32)))


def to_mesh(s):
    g = s.to_mesh()
    return trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts), process=False)


def box(size, at=(0, 0, 0)):
    return trimesh.creation.box(extents=size, transform=trimesh.transformations.translation_matrix(at))


def test_a_thick_block_has_no_thin_wall():
    places, specks = measure(box([30, 20, 10]))
    assert places == [] and specks == 0


def test_a_thin_plate_is_found_and_measured():
    places, _ = measure(box([30, 20, 0.5]))
    assert len(places) == 1
    assert places[0]["thinnest_mm"] == pytest.approx(0.5, abs=0.02)
    assert places[0]["area_mm2"] == pytest.approx(600, rel=0.15)


def test_a_plate_exactly_at_the_limit_passes():
    assert measure(box([30, 20, 0.8]))[0] == []


def test_a_thin_floor_under_a_pocket_is_found_where_it_is():
    block = solid(box([30, 30, 10], (0, 0, 5)))
    pocket = solid(box([8, 8, 10], (6, -4, 5.4)))            # leaves a floor 0.4 mm thick under the pocket
    places, _ = measure(to_mesh(block - pocket))
    assert len(places) == 1
    p = places[0]
    assert p["thinnest_mm"] == pytest.approx(0.4, abs=0.02)
    assert abs(p["at"][0] - 6) <= 4.5 and abs(p["at"][1] + 4) <= 4.5 and p["at"][2] <= 0.5


def test_the_web_between_a_hole_and_an_edge_is_found():
    block = solid(box([30, 30, 10], (0, 0, 5)))
    hole = trimesh.creation.cylinder(radius=2, height=12, sections=64,
                                     transform=trimesh.transformations.translation_matrix((0, 12.6, 5)))   # 0.4 mm from the edge
    places, _ = measure(to_mesh(block - solid(hole)))
    assert len(places) == 1 and places[0]["thinnest_mm"] == pytest.approx(0.4, abs=0.05)
    assert places[0]["at"][1] > 12


def test_a_chamfer_and_a_sharp_corner_are_not_walls():
    wedge = trimesh.creation.extrude_triangulation(                    # a 45 degree wedge: thin at its tip, but not a wall
        np.array([[0, 0], [20, 0], [0, 20]], float), np.array([[0, 1, 2]]), height=20)
    assert measure(wedge)[0] == []


def test_small_fins_are_counted_but_not_reported():
    block = solid(box([30, 30, 10], (0, 0, 5)))
    for x in (-0.5, 0.5):                                     # two slots 0.5 mm apart, 0.6 deep: a fin like those between letters
        block = block - solid(box([0.5, 1.5, 1.2], (x, 0, 10)))
    places, specks = measure(to_mesh(block))
    assert places == [] and specks >= 1
    assert len(measure(to_mesh(block), min_area=0.05)[0]) >= 1


@needs_openscad
@template_model
def test_check_fails_on_a_thin_wall_and_min_wall_changes_the_limit(variant):
    pr = variant(".")
    edit(pr / "model" / "spec.scad", "wall      = 2;", "wall      = 0.6;")
    r = tool("check", project=pr).fails("wall", "under 0.8", "around")
    assert "base" in r.out
    assert list((pr / "out" / "walls").glob("*.png")) or not CAN_DRAW
    report = json.loads((pr / "out" / "check.json").read_text(encoding="utf-8"))
    assert any(row.get("thin") for row in report["walls"])
    pins = [f for f in json.loads((pr / "out" / "view" / "findings" / "findings.json").read_text(encoding="utf-8"))["problems"] if f["kind"] == "wall"]
    assert pins and pins[0]["part"] == "base" and len(pins[0]["at"]) == 3, "pinned on the part for the viewer"

    manifest = pr / "model" / "studio.json"
    m = json.loads(manifest.read_text(encoding="utf-8"))
    m["min_wall"] = 0.5
    manifest.write_text(json.dumps(m), encoding="utf-8")
    assert "wall" not in " ".join(line for line in tool("check", project=pr).out.splitlines() if line.startswith("PROBLEM"))


@needs_openscad
def test_walls_tool_on_its_own(exported):
    pr = exported("examples/bracket")
    assert "no thin walls" in tool("walls", "--no-picture", project=pr).ok().out
    tool("walls", "--no-picture", "--min", "6", project=pr).fails("under 6")        # the bracket is 4 mm thick
    tool("walls", "nothing_like_this", project=pr).fails("no part named")
