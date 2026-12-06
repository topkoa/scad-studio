"""Seals: O-ring grooves, a bead of flexible filament and the ridge that presses on it, a grommet, the squeeze check."""
import math

import pytest

from conftest import REPO, edit, needs_openscad, tool

LIB = (REPO / "model" / "seals.scad").as_posix()
LINE = "[40, 30], 6"            # a seal line: 40 x 30, corners of radius 6
LENGTH = 2 * (40 - 12) + 2 * (30 - 12) + 2 * math.pi * 6


def build(tmp_path, name, body):
    import trimesh
    from studio.scadrun import scad
    src = tmp_path / f"{name}.scad"
    src.write_text(f"use <{LIB}>\n{body}\n", encoding="utf-8")
    scad(["--export-format", "binstl", "-o", tmp_path / f"{name}.stl", src])
    return trimesh.load_mesh(tmp_path / f"{name}.stl")


def values(tmp_path, *rows):
    from studio.scadrun import scad
    src = tmp_path / "v.scad"
    src.write_text(f"use <{LIB}>\n" + "".join(f'echo(str("V {k}=", {expr}));\n' for k, expr in rows) + "cube(1);\n", encoding="utf-8")
    log = scad(["-o", tmp_path / "v.stl", src]).log
    return {line.split('"V ')[1].split("=")[0]: float(line.split("=")[1].strip('" \r')) for line in log.splitlines() if '"V ' in line}


@needs_openscad
def test_an_o_ring_stands_proud_of_its_groove_by_the_squeeze_and_has_room_to_spread(tmp_path):
    v = values(tmp_path, ("depth", "oring_gland_depth(2, 0.2)"), ("width", "oring_gland_width(2, 0.2)"),
               ("length", f"seal_length({LINE})"), ("ring", "oring_id([30, 30], 15, 2)"))
    assert v["depth"] == pytest.approx(1.6) and v["length"] == pytest.approx(LENGTH, rel=1e-5)
    assert v["depth"] * v["width"] * 0.8 == pytest.approx(math.pi, rel=1e-4), "the squeezed ring fills four fifths of the groove"
    assert v["ring"] == pytest.approx(28), "a ring along a 30 mm circle: 28 mm inside, 2 mm cord"

    cord = build(tmp_path, "cord", f"oring_cord({LINE}, 2);")
    assert cord.is_watertight and cord.bounds[1][2] == pytest.approx(0.4, abs=0.01), "proud by a fifth of its thickness"
    assert cord.bounds[0][2] == pytest.approx(-1.6, abs=0.01), "lying on the groove's floor"
    assert cord.volume == pytest.approx(math.pi * LENGTH, rel=0.02)
    block = "translate([-30, -25, -5]) cube([60, 50, 5]);"
    plain = build(tmp_path, "plain", f"difference() {{ {block} oring_groove({LINE}, 2); }}")
    assert plain.is_watertight and 60 * 50 * 5 - plain.volume == pytest.approx(v["depth"] * v["width"] * LENGTH, rel=0.01)
    held = build(tmp_path, "held", f"difference() {{ oring_cord({LINE}, 2); difference() {{ {block} oring_groove({LINE}, 2); }} }}")
    assert held.volume == pytest.approx(cord.volume, rel=1e-3), "the cord lies in the groove without cutting into the part"

    plug = build(tmp_path, "plug", "difference() { cylinder(d = 20, h = 10, center = true, $fn = 96); oring_groove_radial(20, 2); }")
    bore = build(tmp_path, "bore", "difference() { cylinder(d = 30, h = 10, center = true, $fn = 96); cylinder(d = 20, h = 12, center = true, $fn = 96); oring_groove_radial(20, 2, inside = true); }")
    assert plug.is_watertight and bore.is_watertight
    width = math.pi / (1.7 * 0.8)                                       # 15 % squeeze: 1.7 deep
    assert math.pi * 100 * 10 - plug.volume == pytest.approx(math.pi * (10 ** 2 - 8.3 ** 2) * width, rel=0.02), "cut into the plug"
    assert math.pi * (225 - 100) * 10 - bore.volume == pytest.approx(math.pi * (11.7 ** 2 - 10 ** 2) * width, rel=0.02), "cut into the bore's wall"

    from studio.scadrun import ScadError
    with pytest.raises(ScadError):
        build(tmp_path, "tight", "oring_cord([40, 30], 0.8, 2);")       # a corner tighter than the cord


@needs_openscad
def test_a_bead_fills_its_groove_and_the_squeeze_is_what_the_ridge_pushes_in(tmp_path):
    v = values(tmp_path, ("ridge", "seal_squeeze(2, tongue = 0.5)"), ("proud", "seal_squeeze(1.6, proud = 0.4)"), ("apart", "seal_squeeze(2, tongue = 0.5, gap = 0.3)"))
    assert v["ridge"] == pytest.approx(0.25) and v["proud"] == pytest.approx(0.2) and v["apart"] == pytest.approx(0.1)
    block = "translate([-30, -25, -5]) cube([60, 50, 5]);"
    grooved = build(tmp_path, "grooved", f"difference() {{ {block} seal_groove({LINE}, 3, 2); }}")
    bead = build(tmp_path, "bead", f"seal_bead({LINE}, 3, 2);")
    assert bead.is_watertight and bead.volume == pytest.approx(60 * 50 * 5 - grooved.volume, rel=1e-3), "bead and groove are the same shape"
    assert bead.bounds[1][2] == pytest.approx(0, abs=1e-6) and build(tmp_path, "up", f"seal_bead({LINE}, 3, 2, proud = 0.4);").bounds[1][2] == pytest.approx(0.4)
    ridge = build(tmp_path, "ridge", f"seal_tongue({LINE}, 1.2, 0.5);")
    assert ridge.volume == pytest.approx(1.2 * 0.5 * LENGTH, rel=0.03) and ridge.extents[0] == pytest.approx(41.2, abs=0.01)
    gasket = build(tmp_path, "gasket", f"gasket_flat({LINE}, 6, 1.5);")
    assert gasket.is_watertight and gasket.extents == pytest.approx([46, 36, 1.5], abs=0.01)

    from studio.scadrun import ScadError
    build(tmp_path, "fine", 'seal_check("lid", 0.2); cube(1);')
    for squeeze, says in ((0.05, "will not seal"), (0.45, "Less squeeze")):
        with pytest.raises(ScadError, match=says):
            build(tmp_path, "bad", f'seal_check("lid", {squeeze}); cube(1);')
    with pytest.raises(ScadError):
        build(tmp_path, "sharp", "seal_bead([40, 30], 1, 3, 2);")       # corners tighter than half the band


@needs_openscad
def test_a_grommet_fits_its_hole_and_grips_its_cable(tmp_path):
    g = build(tmp_path, "grommet", "grommet(4, 3);")
    assert g.is_watertight and g.extents == pytest.approx([11.2, 11.2, 3 + 1.6 + 2 + 1.6], abs=0.02)
    radii = sorted({round(math.hypot(x, y), 2) for x, y, z in g.vertices})
    assert radii[0] == pytest.approx(1.8, abs=0.01), "the hole is a tenth smaller than the cable"
    neck = build(tmp_path, "neck", "intersection() { grommet(4, 3); cube([20, 20, 2], center = true); }")
    assert neck.extents[0] == pytest.approx(7.2, abs=0.02), "in the panel it is as wide as grommet_hole_d"
    assert values(tmp_path, ("hole", "grommet_hole_d(4)"))["hole"] == pytest.approx(7.2)


@needs_openscad
def test_the_sealed_box_squeezes_its_seal_and_says_so(variant):
    pr = variant("examples/sealedbox")
    r = tool("check", project=pr).ok()
    assert "seal is flexible: squeezed" in r.out and "against box" in r.out, "the ridge in the bead is reported as a squeeze, not a clash"

    edit(pr / "model" / "parts.scad", "tongue_h = 0.5;", "tongue_h = 0.9;")
    tool("export", project=pr).fails("lid seal", "45 %")
    edit(pr / "model" / "parts.scad", "tongue_h = 0.9;", "tongue_h = 0.1;")
    tool("export", project=pr).fails("lid seal", "will not seal")


@needs_openscad
def test_a_part_marked_flexible_is_squeezed_and_one_that_is_not_clashes(variant):
    pr = variant("examples/sealedbox")
    manifest = pr / "model" / "studio.json"
    edit(manifest, '{"name": "seal", "label": "Lid seal", "filament": "rubber", "parent": "lid", "print_with": "lid",',
         '{"name": "seal", "label": "Lid seal", "kind": "bought", "parent": "lid",')
    tool("check", project=pr).fails("overlap", "seal", "box")           # a hard ring in that groove would not close
    edit(manifest, '"kind": "bought", "parent": "lid",', '"kind": "bought", "flexible": true, "parent": "lid",')
    assert "seal is flexible: squeezed" in tool("check", project=pr).ok().out
    edit(manifest, '"flexible": true', '"flexible": "yes"')
    tool("export", project=pr).fails("flexible")
