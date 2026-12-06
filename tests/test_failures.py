"""The checks must fail when the model is wrong. A check that cannot fail proves nothing."""
import json

import pytest

from conftest import CAN_DRAW, edit, needs_openscad, template_model, tool

pytestmark = needs_openscad


def set_manifest(pr, change):
    p = pr / "model" / "studio.json"
    m = json.loads(p.read_text(encoding="utf-8"))
    change(m)
    p.write_text(json.dumps(m, indent=1), encoding="utf-8")


def found(pr, kind=None):
    """What the check wrote for the viewer to pin on the model: the problems, with where each is."""
    d = json.loads((pr / "out" / "view" / "findings" / "findings.json").read_text(encoding="utf-8"))
    return d if kind is None else [f for f in d["problems"] if f["kind"] == kind]


def test_syntax_error_fails_the_export(variant):
    pr = variant(".")
    scad = pr / "model" / "parts.scad"
    tool("export", project=pr).ok()
    scad.write_text(scad.read_text(encoding="utf-8") + "\nmodule broken( {\n", encoding="utf-8")
    tool("export", project=pr).fails()
    tool("check", project=pr).fails()                       # and no stale mesh is checked in its place


def test_unknown_part_in_manifest_fails(variant):
    pr = variant(".")
    set_manifest(pr, lambda m: m["parts"].append({"name": "ghost", "color": "#ffffff"}))
    tool("export", project=pr).fails("ghost")


@template_model
def test_overlap_is_found_and_located(variant):
    pr = variant(".")
    edit(pr / "model" / "spec.scad", "knuckle_gap = 0.4;", "knuckle_gap = -0.6;")
    r = tool("check", project=pr).fails("overlap", "around")
    assert "base" in r.out and "lid" in r.out
    assert list((pr / "out" / "check").glob("overlap-*.png")) or not CAN_DRAW
    # ... and the viewer gets it as a pin on one of the two parts, in that part's coordinates, with the pose and the overlap itself
    hit, = found(pr, "collision")
    assert hit["part"] == "base" and hit["parts"] == ["base", "lid"] and hit["pose"] == {"lid_open": 0} and "overlap" in hit["text"]
    assert hit["at"][1] > 25 and hit["at"][2] > 28, "at the hinge, behind the back wall and level with the lid"
    assert (pr / "out" / "view" / "findings" / hit["overlap"].split("/")[-1].split("?")[0]).stat().st_size > 84
    assert found(pr)["passed"] is False and found(pr)["count"] == 1
    edit(pr / "model" / "spec.scad", "knuckle_gap = -0.6;", "knuckle_gap = 0.4;")
    tool("check", project=pr).ok()
    after = found(pr)
    assert after["passed"] is True and after["problems"] == [] and after["id"] and set(after["versions"]) >= {"base", "lid", "pin"}


@template_model
def test_joint_travel_past_a_collision_fails(variant):
    pr = variant(".")
    set_manifest(pr, lambda m: m["joints"]["lid_open"].update(max=250))
    tool("check", project=pr).fails("overlap")
    hit = found(pr, "collision")[0]
    assert hit["pose"]["lid_open"] > 110 and "lid_open" in hit["pose_label"], "the pose it happens in, for the viewer to show"
    tool("limits", project=pr).fails()


def test_wrong_insertion_direction_fails(variant):
    pr = variant("examples/controlbox")
    set_manifest(pr, lambda m: m["insertion"][0].update(dir=[1, 0, 0]))
    tool("check", project=pr).fails("insertion")
    hit = found(pr, "insertion")[0]
    assert hit["part"] in hit["parts"] and len(hit["at"]) == 3 and "passes through" in hit["text"]


def test_unreachable_screw_fails(variant):
    pr = variant("examples/controlbox")
    set_manifest(pr, lambda m: m["access"][0].update({"from": [0, 0, -1]}))
    tool("check", project=pr).fails("access")
    hit = found(pr, "access")[0]
    assert hit["part"] and len(hit["at"]) == 3 and "blocked by" in hit["text"]


def test_cable_through_plastic_fails(variant):
    pr = variant("examples/controlbox")
    set_manifest(pr, lambda m: m["cables"][0].update(path=[[-60, 0, 10], [60, 0, 10]]))
    tool("wiring", project=pr).fails("signal lead")


def test_part_too_big_for_the_bed_fails(variant):
    pr = variant("examples/bracket")
    set_manifest(pr, lambda m: m.update(bed=[10, 10, 10]))
    tool("check", project=pr).fails("bed")
    hit = found(pr, "part")[0]
    assert hit["part"] and hit["at"] is None and "bed" in hit["text"], "about the whole part: listed, with no pin"


@template_model
@pytest.mark.parametrize("bad, needle", [
    (lambda m: m["parts"][0].update(name="Bad Name"), "lower_snake_case"),
    (lambda m: m["joints"]["lid_open"].update(min=50, max=10), "min <= max"),
    (lambda m: m["parts"][2].update(parent="nobody"), "unknown parent"),
    (lambda m: m.update(insertion=[{"name": "x", "parts": ["nobody"], "dir": [0, 0, 1], "distance": 5}]), "insertion"),
])
def test_bad_manifest_is_refused_with_a_reason(variant, bad, needle):
    pr = variant(".")
    set_manifest(pr, bad)
    tool("doctor", project=pr).fails(needle)


def test_threads_that_are_too_tight_or_out_of_step_collide(variant):
    pr = variant("examples/jar")
    scad = pr / "model" / "parts.scad"
    tool("check", project=pr).ok()
    edit(scad, "thread_fit = 0.35;", "thread_fit = -0.2;")
    tool("check", project=pr).fails("overlap", "jar", "cap")
    edit(scad, "thread_fit = -0.2;", "thread_fit = 0.35;")
    edit(scad, "translate([0, 0, neck_z]) thread_cut(", "translate([0, 0, neck_z + 1.5]) thread_cut(")      # half a pitch out of step
    tool("check", project=pr).fails("overlap")


def test_a_living_hinge_with_too_narrow_a_gap_cannot_close(variant):
    pr = variant("examples/clamshell")
    scad = pr / "model" / "parts.scad"
    r = tool("check", project=pr).ok()
    assert "strip is a flexure" in r.out
    edit(scad, "gap      = living_hinge_gap(depth, strip_t);", "gap      = 6;")
    tool("check", project=pr).fails("overlap", "half_a", "half_b")
    tool("limits", project=pr).fails("fold")


def test_a_strip_not_marked_as_a_flexure_is_checked_like_any_part(variant):
    pr = variant("examples/clamshell")
    set_manifest(pr, lambda m: m["parts"][1].pop("flexure"))
    r = tool("check", project=pr).fails("strip")
    assert "overlap" in r.out or "wall" in r.out


def test_a_screw_joint_with_the_wrong_lead_or_direction_jams(variant):
    pr = variant("examples/jar")
    tool("check", project=pr).ok()                           # the cap unscrews clear through its whole travel
    set_manifest(pr, lambda m: m["parts"][1]["joint"].update(lead=2))          # the thread's pitch is 3
    tool("check", project=pr).fails("overlap", "cap_turn")
    set_manifest(pr, lambda m: m["parts"][1]["joint"].update(lead="$thread_lead", axis=[0, 0, -1]))
    tool("check", project=pr).fails("overlap")
    set_manifest(pr, lambda m: m["parts"][1]["joint"].pop("lead"))
    tool("doctor", project=pr).fails("lead")
