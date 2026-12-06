"""Gears: teeth that mesh pass the collision check through their travel; a wrong phase, ratio or spacing fails it."""
import json

import pytest

from conftest import REPO, edit, needs_openscad, tool

pytestmark = needs_openscad


def test_sizes_and_ratios(tmp_path):
    from studio.scadrun import scad
    src = tmp_path / "t.scad"
    src.write_text(f"""use <{(REPO / 'model' / 'gears.scad').as_posix()}>
echo(str("V pitch=", gear_pitch_d(1.5, 20)));
echo(str("V outer=", gear_outer_d(1.5, 20)));
echo(str("V centres=", gear_centres(1.5, 14, 28, extra = 0)));
echo(str("V ratio=", gear_ratio(14, 28)));
echo(str("V rack=", rack_ratio(1.5, 14) * 360));
echo(str("V worm=", worm_ratio(20, 2)));
echo(str("V lead=", worm_lead(1.5, 2)));
cube(1);
""", encoding="utf-8")
    log = scad(["-o", tmp_path / "t.stl", src]).log
    v = {line.split('"V ')[1].split("=")[0]: float(line.split("=")[1].strip('" \r')) for line in log.splitlines() if '"V ' in line}
    assert v["pitch"] == 30 and v["outer"] == 33 and v["centres"] == 31.5
    assert v["ratio"] == -0.5 and v["worm"] == -0.1
    assert v["rack"] == pytest.approx(3.14159 * 21, rel=1e-4), "one turn of the pinion moves the rack one pitch circumference"
    assert v["lead"] == pytest.approx(3.14159 * 3, rel=1e-4)


def test_gear_shapes_are_closed_and_the_size_they_say(tmp_path):
    import trimesh
    from studio.scadrun import scad
    lib = (REPO / "model" / "gears.scad").as_posix()
    shapes = {"spur": ("gear_spur(2, 17, 5, bore = 4);", [38, 38, 5]),
              "rack": ("gear_rack(2, 6, 5, back = 3);", [6 * 2 * 3.14159, 2 + 2.5 + 3, 5]),
              "worm": ("gear_worm(1.5, 12, 24, ends = [5, 5]);", [34, 15, 15]),
              "wheel": ("gear_worm_wheel(1.5, 20, 6, 12, bore = 5);", [33, 33, 6])}
    for name, (call, size) in shapes.items():
        src = tmp_path / f"{name}.scad"
        src.write_text(f"use <{lib}>\n{call}\n", encoding="utf-8")
        scad(["--export-format", "binstl", "-o", tmp_path / f"{name}.stl", src])
        t = trimesh.load_mesh(tmp_path / f"{name}.stl")
        assert t.is_watertight and len(t.split()) == 1, name
        assert t.extents == pytest.approx(size, abs=0.25), name


def test_the_example_meshes_and_many_positions_are_tried(variant):
    pr = variant("examples/gears")
    r = tool("check", project=pr).ok()
    poses = int(r.out.split(" pose(s) checked")[0].split()[-1])
    assert poses > 60, "check_steps should add positions between the ends"


@pytest.mark.parametrize("what, old, new, pair", [
    ("a tooth where a gap should be", "turn = gear_gap_turn(gear_n, -90)", "turn = gear_tooth_turn(gear_n, -90)", "pinion"),
    ("axles too close", "gear_centres(mod, pinion_n, gear_n)", "gear_centres(mod, pinion_n, gear_n) - 0.8", "pinion"),
    ("the rack a quarter tooth along", "translate([pinion_at.x, rack_y, 0]) gear_rack", "translate([pinion_at.x + mod * 0.8, rack_y, 0]) gear_rack", "rack"),
    ("the worm half a thread along", "translate(worm_at) gear_worm", "translate(worm_at + [mod * 1.57, 0, 0]) gear_worm", "worm"),
])
def test_gears_that_do_not_mesh_fail_the_check(variant, what, old, new, pair):
    pr = variant("examples/gears")
    edit(pr / "model" / "parts.scad", old, new)
    tool("check", project=pr).fails("overlap", pair)


@pytest.mark.parametrize("name, sign", [("gear_ratio", "$gear_ratio"), ("rack_ratio", "$rack_ratio"), ("worm_ratio", "$worm_ratio")])
def test_a_follower_turning_the_wrong_way_fails_the_check(variant, name, sign):
    pr = variant("examples/gears")
    edit(pr / "model" / "parts.scad", f'["{name}", ', f'["{name}", -1 * ')
    tool("check", project=pr).fails("overlap")


def test_without_extra_positions_a_wrong_ratio_can_slip_through(variant):
    """Why check_steps exists: with the ends and the middle only, the worm wheel turning the wrong way is not seen."""
    pr = variant("examples/gears")
    edit(pr / "model" / "parts.scad", '["worm_ratio", ', '["worm_ratio", -1 * ')
    edit(pr / "model" / "studio.json", '"min": 0, "max": 720, "rest": 0, "unit": "deg", "check_steps": 40', '"min": 0, "max": 720, "rest": 0, "unit": "deg"')
    tool("check", project=pr).ok()


def test_check_steps_must_be_a_sensible_number():
    from studio.project import ManifestError, validate
    m = {"parts": [{"name": "a"}], "joints": {"j": {"min": 0, "max": 90, "check_steps": 40}}}
    validate(m)
    for bad in (1, -3, 2.5, "many", 5000):
        m["joints"]["j"]["check_steps"] = bad
        with pytest.raises(ManifestError):
            validate(m)
