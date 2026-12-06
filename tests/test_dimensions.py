"""studio.dimensions: the model's plain numbers, read from the .scad file and changed in place (the viewer's sliders)."""
import json
import subprocess
import sys

import pytest

from conftest import REPO
from studio import dimensions

SPEC = """// sizes
box       = [80, 50, 30];   // outer size
wall      = 2;  // [1:0.2:4] wall thickness
lid_t     = 3.5;
gap       = -0.25;          // may be negative
inner     = box.x - 2 * wall;      // worked out: follows the others
name      = "box";
on        = true;
pos       = [0, box.y / 2];        // a vector with a sum in it
twice     = 1;
twice     = 2;
module m() { hidden = 5; }
  indented = 7;
"""


def project(tmp_path, text=SPEC, newline="\n"):
    (tmp_path / "model").mkdir()
    with open(tmp_path / "model" / "spec.scad", "w", encoding="utf-8", newline="") as h:
        h.write(text.replace("\n", newline))
    return tmp_path


def test_only_plain_numbers_are_dimensions(tmp_path):
    rows = {r["id"]: r for r in dimensions.read(project(tmp_path))}
    assert list(rows) == ["box[0]", "box[1]", "box[2]", "wall", "lid_t", "gap"]
    assert rows["box[1]"]["value"] == 50 and rows["box[1]"]["note"] == "outer size" and rows["box[1]"]["line"] == 2
    assert (rows["wall"]["min"], rows["wall"]["max"], rows["wall"]["step"], rows["wall"]["note"]) == (1, 4, 0.2, "wall thickness"), \
        "a range written as OpenSCAD's customizer writes it is the slider's range"
    assert rows["gap"]["value"] == -0.25 and rows["gap"]["min"] < -0.25 < rows["gap"]["max"]
    for r in rows.values():
        assert r["min"] <= r["value"] <= r["max"] and r["step"] > 0


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_a_change_rewrites_one_number_and_nothing_else(tmp_path, newline):
    root = project(tmp_path, newline=newline)
    spec = root / "model" / "spec.scad"
    before = spec.read_bytes().decode("utf-8")
    assert dimensions.change(root, "box[1]", 55.5)[1:] == (50.0, 55.5)
    assert dimensions.change(root, "wall", 3)[1:] == (2.0, 3.0)
    assert dimensions.change(root, "gap", 0.1 + 0.2)[1:] == (-0.25, 0.3), "written as a person would write it"
    after = spec.read_bytes().decode("utf-8")
    want = (before.replace("[80, 50, 30];   // outer size", "[80, 55.5, 30];   // outer size")
            .replace("wall      = 2;  // [1:0.2:4]", "wall      = 3;  // [1:0.2:4]").replace("gap       = -0.25; ", "gap       = 0.3; "))
    assert after == want, "comments, spacing and line endings are as they were"
    assert {r["id"]: r["value"] for r in dimensions.read(root)}["box[1]"] == 55.5


@pytest.mark.parametrize("ident, value", [
    ("inner", 1), ("name", 1), ("twice", 1), ("hidden", 1), ("indented", 1), ("pos[0]", 1), ("box[3]", 1), ("box", 1), ("nothing", 1),
    ("wall; cube(1)", 1), ("../studio.json", 1),
    ("wall", float("nan")), ("wall", float("inf")), ("wall", 1e7), ("wall", "3"), ("wall", True), ("wall", None), ("wall", [1]),
])
def test_what_is_not_a_listed_number_cannot_be_changed(tmp_path, ident, value):
    root = project(tmp_path)
    before = (root / "model" / "spec.scad").read_bytes()
    with pytest.raises(ValueError):
        dimensions.change(root, ident, value)
    assert (root / "model" / "spec.scad").read_bytes() == before


def test_without_a_spec_file_the_source_files_own_numbers_count_but_not_its_switches(tmp_path):
    (tmp_path / "model").mkdir()
    (tmp_path / "model" / "studio.json").write_text(json.dumps({
        "name": "x", "source": "model/parts.scad", "parts": [{"name": "a"}], "joints": {"lid_open": {"min": 0, "max": 90}},
        "actuators": [{"id": "servo"}], "defines": {"quality": 2}}), encoding="utf-8")
    (tmp_path / "model" / "parts.scad").write_text('part = "assembly";\nlid_open = 0;\nservo = 10;\nquality = 1;\nwidth = 12;\nmodule a() { cube(width); }\n', encoding="utf-8")
    assert [r["id"] for r in dimensions.read(tmp_path)] == ["width"]
    with pytest.raises(ValueError):
        dimensions.change(tmp_path, "lid_open", 45)
    assert dimensions.read(tmp_path / "nowhere") == []


def test_claude_is_told_once_what_the_user_changed_from_the_viewer(tmp_path):
    root = project(tmp_path)
    hook = lambda: subprocess.run([sys.executable, "-m", "studio.pending_marks", "--project", str(root)], cwd=REPO,
                                  capture_output=True, text=True, encoding="utf-8").stdout
    assert hook() == ""
    for ident, value in (("wall", 2.4), ("wall", 3), ("lid_t", 4), ("lid_t", 3.5)):        # the lid slider went back where it was
        _, old, new = dimensions.change(root, ident, value)
        dimensions.note(root, ident, old, new)
    out = hook()
    assert "wall 2 -> 3" in out and "lid_t" not in out and "do not put them back" in out
    assert hook() == "", "said once"
    _, old, new = dimensions.change(root, "wall", 2)
    dimensions.note(root, "wall", old, new)
    assert "wall 3 -> 2" in hook(), "a change after Claude was told is a new one"


def test_the_tool_lists_and_sets(tmp_path):
    root = project(tmp_path)
    run = lambda *a: subprocess.run([sys.executable, "-m", "studio.dimensions", *a, "--project", str(root)], cwd=REPO,
                                    capture_output=True, text=True, encoding="utf-8")
    listed = run().stdout
    assert "model/spec.scad" in listed and "box[2]" in listed and "wall thickness" in listed and "inner" not in listed
    assert "wall: 2 -> 2.6" in run("set", "wall", "2.6").stdout
    assert run("set", "inner", "5").returncode == 1 and run("set", "wall", "thick").returncode != 0
    assert "wall      = 2.6;" in (root / "model" / "spec.scad").read_text(encoding="utf-8")
