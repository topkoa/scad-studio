"""Drive parts: shafts and their holes, a wheel with a separate tyre, a universal joint that follows by table,
rod ends on a part with a list of joints, tracks."""
import json

import pytest

from conftest import REPO, edit, needs_openscad, tool

LIB = (REPO / "model" / "drive.scad").as_posix()


# ---------- a follower read off a table ----------
def test_follow_reads_a_table_and_still_does_ratios():
    from studio.project import follow
    assert follow({"ratio": -2, "offset": 1}, 3) == -5
    assert follow({}, 7) == 7
    c = {"table": [[0, 0], [90, 10], [180, 0]]}
    assert follow(c, 45) == 5 and follow(c, 135) == 5
    assert follow(c, -20) == 0 and follow(c, 400) == 0, "held flat past the ends"
    c["period"] = 180
    assert follow(c, 225) == 5 and follow(c, -45) == pytest.approx(5), "with a period it comes round again"


def test_a_table_must_be_points_with_x_rising():
    from studio.project import ManifestError, validate
    def manifest(table, **more):
        return {"parts": [{"name": "a"}], "joints": {"j": {"min": 0, "max": 90}, "k": {"min": -90, "max": 90}},
                "coupled": [{"joint": "k", "from": "j", "table": table, **more}]}
    validate(manifest([[0, 0], [90, 10]]))
    validate(manifest("$printed_by_the_model", period=360))
    for bad in ([[0, 0]], [[90, 0], [0, 10]], [[0, 0], [0, 5]], [[0], [1]], "not_a_reference", 7):
        with pytest.raises(ManifestError):
            validate(manifest(bad))
    with pytest.raises(ManifestError):
        validate(manifest([[0, 0], [90, 10]], period=-1))


# ---------- shapes ----------
def build(tmp_path, name, body):
    import trimesh
    from studio.scadrun import scad
    src = tmp_path / f"{name}.scad"
    src.write_text(f"use <{LIB}>\n{body}\n", encoding="utf-8")
    scad(["--export-format", "binstl", "-o", tmp_path / f"{name}.stl", src])
    return trimesh.load_mesh(tmp_path / f"{name}.stl")


@needs_openscad
def test_a_shaft_goes_in_its_hole_and_nothing_else_does(tmp_path):
    rod = build(tmp_path, "rod", 'shaft_rod(5, 10, "d", 4.2);')
    assert rod.is_watertight and rod.extents == pytest.approx([5, 4.2, 10], abs=0.02)
    for kind, flat, size in (("d", 4.2, [5.3, 4.5]), ("dd", 3.7, [5.3, 4.0]), ("round", 0, [5.3, 5.3])):
        hole = build(tmp_path, f"hole_{kind}", f'difference() {{ translate([-6, -6, 0]) cube([12, 12, 4]); shaft_hole(5, 4, "{kind}", {flat}, fit = 0.15); }}')
        gone = 12 * 12 * 4 - hole.volume
        made = build(tmp_path, f"plug_{kind}", f'shaft_rod(5.3, 4, "{kind}", {flat + 0.3});')
        assert gone == pytest.approx(made.volume, rel=0.01), f"{kind}: the hole is the shaft's section grown by the fit"
        assert made.extents[:2] == pytest.approx(size, abs=0.03)
    from studio.scadrun import ScadError
    with pytest.raises(ScadError):
        build(tmp_path, "bad", 'shaft_rod(5, 10, "d", 6);')
    with pytest.raises(ScadError):
        build(tmp_path, "worse", 'shaft_rod(5, 10, "star", 4);')


@needs_openscad
@pytest.mark.parametrize("tread", ["blocks", "bars", "ribs", "smooth"])
def test_tyre_and_rim_fit_each_other(tmp_path, tread):
    rim = build(tmp_path, "rim", "wheel_rim(60, 16, tyre = 4);")
    tyre = build(tmp_path, f"tyre_{tread}", f'wheel_tyre(60, 16, tyre = 4, tread = "{tread}");')
    both = build(tmp_path, f"both_{tread}", f'wheel_rim(60, 16, tyre = 4); wheel_tyre(60, 16, tyre = 4, tread = "{tread}");')
    for t in (rim, tyre):
        assert t.is_watertight and len(t.split()) == 1
    assert tyre.extents[:2] == pytest.approx([60, 60], abs=0.05), "the wheel is the diameter asked for, tread included"
    assert rim.extents[:2] == pytest.approx([54.4, 54.4], abs=0.05), "52 mm rim and a 1.2 mm key"
    assert both.volume == pytest.approx(rim.volume + tyre.volume, rel=2e-3), "the tyre's groove is exactly the rim's key: no gap, no overlap"


# ---------- the examples ----------
@needs_openscad
def test_a_tyre_made_smaller_to_stretch_on_is_reported_as_squeezed_not_as_a_clash(variant):
    pr = variant("examples/wheel")
    assert "squeezed" not in tool("check", project=pr).ok().out, "printed fused, the tyre meets the rim exactly"
    edit(pr / "model" / "parts.scad", 'tread = "blocks");', 'tread = "blocks", fit = -0.3);')
    r = tool("check", project=pr).ok()                           # a flexible part pressed against a hard one is a fit, and said so
    assert "tyre is flexible: squeezed" in r.out and "against rim" in r.out


@needs_openscad
def test_a_wheel_on_the_wrong_section_of_axle_does_not_go_on(variant):
    pr = variant("examples/wheel")
    edit(pr / "model" / "parts.scad", "shaft = axle, shaft_fit = axle_fit);", 'shaft = [5, "d", 3.4], shaft_fit = axle_fit);')
    tool("check", project=pr).fails("axle and rim overlap")


@needs_openscad
def test_universal_joint_angles(tmp_path):
    from studio.scadrun import scad
    src = tmp_path / "t.scad"
    src.write_text(f"""use <{LIB}>
echo(str("V start_tilt=", ujoint_angles(0, 25)[0]));
echo(str("V start_out=", ujoint_angles(0, 25)[1]));
echo(str("V quarter_tilt=", ujoint_angles(90, 25)[0]));
echo(str("V quarter_out=", ujoint_angles(90, 25)[1]));
echo(str("V straight=", norm(ujoint_angles(73, 0))));
echo(str("V rows=", len(ujoint_out_table(25))));
echo(str("V strain=", ujoint_snap_strain(20, 25)));
cube(1);
""", encoding="utf-8")
    log = scad(["-o", tmp_path / "t.stl", src]).log
    v = {line.split('"V ')[1].split("=")[0]: float(line.split("=")[1].strip('" \r')) for line in log.splitlines() if '"V ' in line}
    assert v["start_tilt"] == pytest.approx(0, abs=1e-6) and v["start_out"] == pytest.approx(25)
    assert abs(v["quarter_tilt"]) == pytest.approx(25) and v["quarter_out"] == pytest.approx(0, abs=1e-6), "a quarter turn on, the bend is taken by the other pair of pins"
    assert v["straight"] == pytest.approx(0, abs=1e-6), "shafts in line: nothing tilts"
    assert v["rows"] == 73
    assert v["strain"] < 0.025, "the default yoke can be sprung over its cross in PETG"


@needs_openscad
def test_the_joint_turns_in_its_frame_and_a_wrong_table_does_not(variant):
    pr = variant("examples/ujoint")
    r = tool("check", project=pr).ok()
    assert int(r.out.split(" pose(s) checked")[0].split()[-1]) >= 36
    m = json.loads((pr / "out" / "view" / "manifest.json").read_text(encoding="utf-8"))
    table = m["coupled"][1]["table"]
    assert len(table) == 73 and table[0] == [0, 25], "the model's table reached the manifest"

    edit(pr / "model" / "parts.scad", '["out_table", ujoint_out_table(bend)]', '["out_table", ujoint_out_table(bend - 8)]')
    tool("check", project=pr).fails("overlap", "yoke_out")      # the driven shaft no longer points down its bearing


@needs_openscad
def test_ears_too_stiff_to_spring_over_the_cross_stop_the_build(variant):
    pr = variant("examples/ujoint")
    edit(pr / "model" / "parts.scad", 'material  = "PETG";', 'material  = "PLA";')
    tool("export", project=pr).fails("yoke ears", "PLA")


# ---------- tracks ----------
TRACK = """use <{lib}>
links = 26; pitch = 12; teeth = 10; w = 20;
phase = 0; slip = 0; what = "hit";
module sprockets() {{
    track_sprocket(pitch, teeth, w, turn = track_turn("a", links, teeth, phase + slip));
    translate([track_centres(links, pitch, teeth), 0, 0]) track_sprocket(pitch, teeth, w, turn = track_turn("b", links, teeth, phase + slip));
}}
module loop() {{ track_loop(links, pitch, teeth, phase) track_link(pitch, w); }}
if (what == "hit") intersection() {{ sprockets(); loop(); }}
else if (what == "neighbours") for (i = [0 : links - 1]) intersection() {{
    track_place(i, links, pitch, teeth, phase) track_link(pitch, w);
    track_place(i + 1, links, pitch, teeth, phase) track_link(pitch, w);
}}
else if (what == "link") track_link(pitch, w);
else if (what == "pins") {{
    for (i = [0 : links]) echo(str("P ", track_pin(i, links, pitch, teeth, phase)));
    cube(1);
}}
"""


@needs_openscad
def test_sprocket_teeth_stay_in_the_links_windows_as_the_track_runs(tmp_path):
    from studio.scadrun import scad
    src = tmp_path / "track.scad"
    src.write_text(TRACK.format(lib=LIB), encoding="utf-8")
    out = tmp_path / "hit.stl"
    for step in range(10):                                    # one link's worth of travel, in tenths
        r = scad(["-o", out, "-D", f"phase={step / 10}", src], allow_empty=True)
        assert r.empty, f"sprocket and track overlap with the track {step / 10} of a link on"
    assert not scad(["-o", out, "-D", "slip=0.5", src], allow_empty=True).empty, "sprockets half a tooth out must hit the links"


@needs_openscad
def test_links_do_not_run_into_their_neighbours_and_the_loop_closes(tmp_path):
    import numpy as np
    from studio.scadrun import scad
    src = tmp_path / "track.scad"
    src.write_text(TRACK.format(lib=LIB), encoding="utf-8")
    for phase in (0, 0.3, 0.7):
        assert scad(["-o", tmp_path / "n.stl", "-D", 'what="neighbours"', "-D", f"phase={phase}", src], allow_empty=True).empty, \
            f"two links overlap at phase {phase}"
        log = scad(["-o", tmp_path / "p.stl", "-D", 'what="pins"', "-D", f"phase={phase}", src]).log
        pins = np.array([json.loads(line.split('"P ')[1].rstrip('" \r')) for line in log.splitlines() if '"P ' in line])
        assert len(pins) == 27 and np.allclose(pins[0], pins[-1], atol=1e-4), "the loop does not close"
        gaps = np.linalg.norm(np.diff(pins, axis=0), axis=1)
        assert np.abs(gaps - 12).max() < 0.06, "pins are not one pitch apart all the way round"


@needs_openscad
def test_a_link_is_closed_and_a_loop_that_cannot_close_is_refused(tmp_path):
    import trimesh
    from studio.scadrun import ScadError, scad
    src = tmp_path / "track.scad"
    src.write_text(TRACK.format(lib=LIB), encoding="utf-8")
    scad(["--export-format", "binstl", "-o", tmp_path / "link.stl", "-D", 'what="link"', src])
    t = trimesh.load_mesh(tmp_path / "link.stl")
    assert t.is_watertight and len(t.split()) == 1
    for bad in ("links=25", "teeth=9"):
        with pytest.raises(ScadError):
            scad(["-o", tmp_path / "bad.stl", "-D", bad, src])
    thin = tmp_path / "thin.scad"
    thin.write_text(f"use <{LIB}>\ntrack_link(12, 20, t = 3);\n", encoding="utf-8")
    with pytest.raises(ScadError):
        scad(["-o", tmp_path / "thin.stl", thin])


@needs_openscad
def test_the_track_example_prints_one_link_many_times(variant):
    pr = variant("examples/track")
    tool("check", project=pr).ok()
    m = json.loads((pr / "out" / "view" / "manifest.json").read_text(encoding="utf-8"))
    by = {p["name"]: p for p in m["parts"]}
    assert by["link"]["print"]["qty"] == 26 and by["track"]["print"] is False
    tool("print_prep", project=pr).ok()
    report = json.loads((pr / "out" / "print" / "report.json").read_text(encoding="utf-8"))
    assert {o["object"]: o["qty"] for o in report["objects"]}.get("link") == 26
    assert "track" not in {o["object"] for o in report["objects"]}, "the loop drawn for reference is not a print"


# ---------- rod ends, and a part with more than one joint ----------
def test_a_part_may_have_a_list_of_joints_applied_in_order():
    import numpy as np
    from studio.check import world_matrices
    from studio.project import ManifestError, validate
    def manifest(joint):
        return {"parts": [{"name": "a"}, {"name": "b", "parent": "a", "joint": joint}],
                "joints": {"yaw": {"min": -90, "max": 90}, "pitch": {"min": -90, "max": 90}}}
    yaw = {"id": "yaw", "type": "revolute", "origin": [0, 0, 0], "axis": [0, 0, 1]}
    pitch = {"id": "pitch", "type": "revolute", "origin": [0, 0, 0], "axis": [0, 1, 0]}
    m = manifest([yaw, pitch])
    validate(m)
    at = world_matrices(np, m, {"yaw": 90, "pitch": 90})["b"] @ [1, 0, 0, 1]
    assert at[:3] == pytest.approx([0, 0, -1], abs=1e-9), "pitched first, about its own axis, then carried round by the yaw"
    m = manifest([pitch, yaw])
    at = world_matrices(np, m, {"yaw": 90, "pitch": 90})["b"] @ [1, 0, 0, 1]
    assert at[:3] == pytest.approx([0, 1, 0], abs=1e-9), "the other order is another pose"
    for bad in ([], [yaw, yaw], [yaw, pitch, yaw, pitch], [yaw, {"id": "pitch", "type": "wobble", "origin": [0, 0, 0], "axis": [0, 1, 0]}],
                [yaw, {"id": "nowhere", "type": "revolute", "origin": [0, 0, 0], "axis": [0, 1, 0]}]):
        with pytest.raises(ManifestError):
            validate(manifest(bad))


@needs_openscad
def test_a_rod_end_holds_its_ball_and_leans_as_far_as_it_says(tmp_path):
    from studio.scadrun import scad
    eye = build(tmp_path, "eye", "rod_end_housing(12, shank = [6, 20]);")
    ball = build(tmp_path, "ball", "rod_end_ball(12, 4.3);")
    assert eye.is_watertight and ball.is_watertight
    assert eye.bounds[0][2] == pytest.approx(ball.bounds[0][2], abs=0.01), "both lie on the bed"
    assert ball.extents[0] > 2 * 5.6, "the ball is wider than the eye's opening (11.2 mm): it cannot come out"

    def meet(body):
        src = tmp_path / "meet.scad"
        src.write_text(f"use <{LIB}>\nintersection() {{ {body} }}\n", encoding="utf-8")
        if scad(["--export-format", "binstl", "-o", tmp_path / "meet.stl", src], allow_empty=True).empty:
            return False
        import trimesh
        return abs(trimesh.load_mesh(tmp_path / "meet.stl").volume) > 0.01      # faces that only touch leave a skin of no volume
    assert not meet("rod_end_housing(12); rod_end_ball(12, 4.3);"), "printed in place: a gap all round"
    assert meet("rod_end_housing(12, gap = -0.1); rod_end_ball(12, 4.3);")
    assert not meet("rod_end_ball(12, 4.3); rod_end_stud(12, pin = 4);"), "the ball drops on its pin"
    src = tmp_path / "t.scad"
    src.write_text(f'use <{LIB}>\necho(str("V tilt=", rod_end_tilt(12, 4)));\necho(str("V lean=", ball_lean([20, 0])));\necho(str("V turns=", ball_turns(turn_about([0, 1, 0], 10) * turn_about([1, 0, 0], 20) * [0, 0, 1])));\ncube(1);\n', encoding="utf-8")
    log = scad(["-o", tmp_path / "t.stl", src]).log
    v = {line.split('"V ')[1].split("=")[0]: line.split("=")[1].strip('" \r') for line in log.splitlines() if '"V ' in line}
    tilt = float(v["tilt"])
    assert 20 < tilt < 35 and float(v["lean"]) == pytest.approx(20)
    assert json.loads(v["turns"]) != pytest.approx([20, 10]), "turns are about X then Y, not the other way round"
    for way in ("[a, 0, 0]", "[0, a, 0]", "[-a, 0, 0]"):
        lean = "a = {a}; rotate(" + way + ") rod_end_housing(12, shank = [6, 0]); rod_end_stud(12, pin = 4, shoulder = 6);"
        assert not meet(lean.format(a=tilt - 1.5)), f"{way}: clear just inside the lean it allows"
        assert meet(lean.format(a=tilt + 1.5)), f"{way}: on the shoulder just past it"


@needs_openscad
def test_the_tie_rod_stays_on_both_pins_and_a_wrong_table_does_not(variant):
    pr = variant("examples/tierod")
    r = tool("check", project=pr).ok()
    assert int(r.out.split(" pose(s) checked")[0].split()[-1]) >= 20
    m = json.loads((pr / "out" / "view" / "manifest.json").read_text(encoding="utf-8"))
    rod = next(p for p in m["parts"] if p["name"] == "rod")
    assert [j["id"] for j in rod["joint"]] == ["rod_yaw", "rod_pitch"] and len(rod["joint"][1]["axis"]) == 3
    assert next(p for p in m["parts"] if p["name"] == "ball_b")["print_with"] == "rod"

    edit(pr / "model" / "parts.scad", '["rod_yaw_table", table(function (t) rod_yaw(t))]', '["rod_yaw_table", table(function (t) 0)]')
    tool("check", project=pr).fails("overlap", "ball_b")       # a rod that does not swing on the lever's ball misses the crank's pin


@needs_openscad
def test_a_ball_that_does_not_swivel_binds_on_a_leaning_pin(variant):
    pr = variant("examples/tierod")
    edit(pr / "model" / "parts.scad", '["ball_b_x_table", table(function (t) ball_b_turns(t)[0])]', '["ball_b_x_table", table(function (t) 0)]')
    tool("check", project=pr).fails("overlap", "ball_b", "lever_b")


@needs_openscad
def test_a_pin_leaning_further_than_the_rod_end_allows_stops_the_build(variant):
    pr = variant("examples/tierod")
    edit(pr / "model" / "parts.scad", "swing    = 25;", "swing    = 35;")
    tool("export", project=pr).fails("rod leans", "allows")
