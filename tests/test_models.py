"""Every shipped model passes every tool that applies to it."""
import json
import zipfile

import pytest

from conftest import MODELS, edit, needs_openscad, needs_pictures, template_model, tool

pytestmark = needs_openscad


def manifest(pr):
    return json.loads((pr / "out" / "view" / "manifest.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("model", MODELS)
def test_export_writes_every_part(exported, model):
    pr = exported(model)
    m = manifest(pr)
    for p in m["parts"]:
        f = pr / "out" / "view" / f"{p['name']}.stl"
        assert f.exists() and f.stat().st_size > 84, f"{p['name']}: no mesh"
    assert "$" not in json.dumps([p.get("joint") for p in m["parts"]]), "an unresolved $reference is left in the joints"


@pytest.mark.parametrize("model", MODELS)
def test_check_passes(exported, model):
    r = tool("check", project=exported(model)).ok()
    assert "all checks pass" in r.out


@pytest.mark.parametrize("model", MODELS)
def test_limits(exported, model):
    pr = exported(model)
    tool("limits", project=pr).ok()
    assert (pr / "out" / "limits.json").exists()


@pytest.mark.parametrize("model", MODELS)
def test_print_files_and_plates(exported, model):
    pr = exported(model)
    tool("print_prep", project=pr).ok()
    report = json.loads((pr / "out" / "print" / "report.json").read_text(encoding="utf-8"))
    assert report
    assert list((pr / "out" / "print").glob("*.stl"))
    tool("plates", project=pr).ok()
    assert list((pr / "out" / "print" / "plates").glob("*"))


@pytest.mark.parametrize("model", MODELS)
def test_sheet_with_outlines(exported, model):
    pr = exported(model)
    tool("sheet", "--outlines", "--no-pictures", project=pr).ok()
    sheet = pr / "out" / "sheet"
    assert list(sheet.glob("*.html")) and list(sheet.glob("*.md"))
    assert (sheet / "outlines.html").exists()


@pytest.mark.parametrize("model", MODELS)
def test_ids(exported, model):
    tool("ids", project=exported(model)).ok()


@needs_pictures
def test_render_makes_pictures(exported):
    pr = exported("examples/bracket")
    tool("render", "--views", "iso,front", project=pr).ok()
    pics = list((pr / "renders").glob("*.png"))
    assert len(pics) >= 2 and all(p.stat().st_size > 1000 for p in pics)


@needs_pictures
def test_guide(exported):
    pr = exported("examples/controlbox")
    tool("guide", "--size", "480x360", project=pr).ok()
    g = pr / "out" / "guide"
    text = (g / "ASSEMBLY.md").read_text(encoding="utf-8")
    assert "Slide the driver board in" in text and (g / "assembly.html").exists()
    assert len(list((g / "img").glob("*.png"))) >= 4


def test_wiring(exported):
    pr = exported("examples/controlbox")
    tool("wiring", project=pr).ok()
    w = json.loads((pr / "out" / "wiring" / "wiring.json").read_text(encoding="utf-8"))
    text = json.dumps(w)
    assert "signal lead" in text and "power lead" in text
    assert "controller GP0" in (pr / "out" / "wiring" / "wiring.md").read_text(encoding="utf-8")


def test_space_finds_room_and_refuses_the_impossible(exported):
    pr = exported("examples/controlbox")
    tool("space", "--box", "20", "12", "6", "--no-picture", project=pr).ok()
    r = json.loads((pr / "out" / "space.json").read_text(encoding="utf-8"))
    assert r["box"]["places"]
    tool("space", "--box", "400", "400", "400", "--no-picture", project=pr).fails()


@pytest.mark.parametrize("model", ["examples/lightpad", "examples/coupons"])
def test_circuits(exported, model):
    tool("circuits", project=exported(model)).ok()


def test_control_code_runs_in_the_simulator(exported):
    pr = exported("examples/waver")
    r = tool("sim.run", "--seconds", "2", "--press", "wave", project=pr).ok()
    assert "arm_servo" in r.out


@needs_pictures
@template_model
def test_showcase_frames(exported):
    pr = exported(".")
    tool("showcase", "--joint", "lid_open", "--frames", "4", "--size", "320", project=pr).ok()
    assert len(list((pr / "out" / "showcase").rglob("*.png"))) >= 4


@needs_pictures
def test_release_bundle(exported):
    pr = exported("examples/bracket")
    tool("release", "--tag", "test", "--force", project=pr).ok()
    zips = list((pr / "out" / "release").glob("*.zip"))
    assert len(zips) == 1
    names = zipfile.ZipFile(zips[0]).namelist()
    assert any(n.endswith(".stl") for n in names) and any("sheet" in n for n in names)


@template_model
def test_addon_kit_and_check(variant):
    trimesh = pytest.importorskip("trimesh")
    pr = variant(".")
    p = pr / "model" / "studio.json"
    m = json.loads(p.read_text(encoding="utf-8"))
    m["addon"] = {"reference": ["base"], "keep_out": ["lid", "pin"], "clear": 0.3}
    p.write_text(json.dumps(m), encoding="utf-8")
    tool("addon", "kit", project=pr).ok()
    kit = pr / "out" / "addon"
    assert next(kit.rglob("reference.stl")).exists() and next(kit.rglob("keep_out.stl")).exists()
    assert list(kit.rglob("*.zip"))

    good, bad = pr / "good.stl", pr / "bad.stl"
    box = trimesh.creation.box(extents=[10, 10, 10])
    box.apply_translation([80, 0, 10])                       # beside the box, touching nothing
    box.export(good)
    tool("addon", "check", good, project=pr).ok()
    box.apply_translation([-42, 0, 0])                       # through the side wall of the base
    box.export(bad)
    tool("addon", "check", bad, project=pr).fails()


def test_printed_record_notices_a_change(variant):
    pr = variant("examples/bracket")
    scad = pr / "model" / "parts.scad"
    tool("printed", "mark", "--all", project=pr).ok()
    assert "up to date" in tool("printed", "status", project=pr).ok().out
    scad.write_text(scad.read_text(encoding="utf-8") + "\n// a comment changes no geometry\n", encoding="utf-8")
    assert "up to date" in tool("printed", "status", project=pr).ok().out
    edit(scad, "thick   = 4;", "thick   = 5;")
    r = tool("printed", "status", project=pr).ok()
    assert "up to date" not in r.out and "bracket" in r.out


def test_doctor():
    assert "ready" in tool("doctor").ok().out
