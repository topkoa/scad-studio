"""Flexures: the sums for how far plastic may bend, the flat spring, and joint limits that come from the model."""
import json
import shutil

import pytest

from conftest import REPO, edit, needs_openscad, tool

pytestmark = needs_openscad


def values(tmp_path, body):
    """Run a few lines of OpenSCAD against flexures.scad and return what they echo as V name=value."""
    from studio.scadrun import scad
    src = tmp_path / "t.scad"
    src.write_text(f"use <{(REPO / 'model' / 'flexures.scad').as_posix()}>\n{body}\ncube(1);\n", encoding="utf-8")
    log = scad(["-o", tmp_path / "t.stl", src]).log
    return {line.split('"V ')[1].split("=")[0]: float(line.split("=")[1].strip('" \r')) for line in log.splitlines() if '"V ' in line}


def test_strain_sums(tmp_path):
    v = values(tmp_path, """
        echo(str("V arm=", beam_strain(20, 1.2, 2)));
        echo(str("V twice_as_long=", beam_strain(40, 1.2, 2)));
        echo(str("V reach=", beam_travel(20, 1.2, "PETG")));
        echo(str("V back=", beam_strain(20, 1.2, beam_travel(20, 1.2, "PETG"))));
        echo(str("V spring=", flat_spring_travel(14, 1.2, 4, 3.9, "PETG")));
        echo(str("V spring_strain=", flat_spring_strain(14, 1.2, 4, flat_spring_travel(14, 1.2, 4, 3.9, "PETG"))));
        echo(str("V close_bars=", flat_spring_travel(30, 0.8, 5, 2.0, "PETG")));
        echo(str("V soft=", flat_spring_rate(14, 1.2, 4, 8, "PETG")));
        echo(str("V stiff=", flat_spring_rate(14, 1.2, 4, 4, "PETG")));
    """)
    assert v["arm"] == pytest.approx(1.5 * 1.2 * 2 / 400)
    assert v["twice_as_long"] == pytest.approx(v["arm"] / 4), "strain falls with the square of the length"
    assert v["back"] == pytest.approx(0.025), "the furthest push strains the arm exactly to the limit"
    assert v["spring_strain"] == pytest.approx(0.025), "a spring pressed to its travel is at the limit"
    assert v["close_bars"] == pytest.approx(4 * (2.0 - 0.8)), "bars that touch first set the travel"
    assert v["stiff"] > v["soft"] > 0


def test_too_much_bending_stops_the_build(tmp_path):
    from studio.scadrun import ScadError
    values(tmp_path, 'flex_check("long arm", beam_strain(30, 1.2, 1.2), "PETG");')
    with pytest.raises(ScadError) as e:
        values(tmp_path, 'flex_check("stubby latch", beam_strain(6.6, 1.6, 1.2), "PETG");')
    assert "stubby latch" in str(e.value) and "PETG" in str(e.value)
    with pytest.raises(ScadError):
        values(tmp_path, 'flex_check("arm", 0.01, "UNOBTAINIUM");')


def test_the_spring_is_one_closed_body_and_refuses_bars_that_would_fuse(tmp_path):
    import trimesh
    from studio.scadrun import ScadError, scad
    lib = (REPO / "model" / "flexures.scad").as_posix()
    for along in ("y", "x"):
        src = tmp_path / f"s_{along}.scad"
        src.write_text(f'use <{lib}>\nflat_spring([5, 5, 0], length = 20, width = 16, t = 0.8, h = 4, legs = 6, along = "{along}");\n', encoding="utf-8")
        scad(["--export-format", "binstl", "-o", tmp_path / "s.stl", src])
        t = trimesh.load_mesh(tmp_path / "s.stl")
        assert t.is_watertight and len(t.split()) == 1
        lo, hi = t.bounds
        run = 1 if along == "y" else 0
        assert lo[run] == pytest.approx(5 - 0.4, abs=0.01) and hi[run] == pytest.approx(25 + 0.4, abs=0.01), "it reaches into both neighbours"
        assert hi[1 - run] - lo[1 - run] == pytest.approx(16, abs=0.01)
    src = tmp_path / "tight.scad"
    src.write_text(f"use <{lib}>\nflat_spring([0, 0, 0], length = 10, width = 16, t = 0.8, legs = 8);\n", encoding="utf-8")
    with pytest.raises(ScadError):
        scad(["-o", tmp_path / "tight.stl", src])


def test_a_joint_takes_its_travel_from_the_model(variant):
    pr = variant("examples/pushbutton")
    tool("export", project=pr).ok()
    m = json.loads((pr / "out" / "view" / "manifest.json").read_text(encoding="utf-8"))
    travel = m["joints"]["press"]["max"]
    assert 2 < travel < 4 and travel != round(travel, 2), "the example's travel comes from the spring, not a round number"
    tool("limits", project=pr).ok()                           # a limit that is not a round number is still clear to its end

    edit(pr / "model" / "parts.scad", 'material   = "PETG";', 'material   = "PLA";')      # a stiffer, more brittle plastic: less travel
    tool("export", project=pr).ok()
    less = json.loads((pr / "out" / "view" / "manifest.json").read_text(encoding="utf-8"))["joints"]["press"]["max"]
    assert less == pytest.approx(travel * 0.015 / 0.025, rel=1e-3)        # OpenSCAD prints six figures


def test_limits_from_the_model_are_checked_once_filled_in(variant):
    pr = variant("examples/pushbutton")
    edit(pr / "model" / "studio.json", '"min": 0, "max": "$travel"', '"min": 5, "max": "$travel"')
    tool("export", project=pr).fails("joint press", "min <= rest <= max")
    edit(pr / "model" / "studio.json", '"min": 5, "max": "$travel"', '"min": 0, "max": "$no_such_value"')
    tool("export", project=pr).fails("$no_such_value")
