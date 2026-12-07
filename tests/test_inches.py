"""The viewer in inches: what the page shows changes, the model and what Claude is sent stay in mm."""
import json
import shutil
import subprocess
import sys

import pytest

from conftest import REPO
from test_features import NODE, ask

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def test_sizes_are_shown_in_the_unit_chosen(tmp_path):
    lib = tmp_path / "units.mjs"
    shutil.copyfile(REPO / "viewer" / "units.js", lib)
    r = subprocess.run([NODE, str(REPO / "tests" / "js" / "units_run.mjs"), str(lib)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr[-3000:]
    got = json.loads(r.stdout)
    mm, inch = got["mm"], got["in"]
    assert (mm["inch"], mm["name"], mm["len"], mm["len1"], mm["num"], mm["toMm"], mm["typed"]) == (False, "mm", "25.40 mm", "12.7 mm", "1.27", 2, 25.4)
    assert mm["text"].startswith("wall 0.6 mm thick") and mm["feature"] == "hole Ø6, 10 long, axis Z", "in mm nothing is rewritten"
    assert (inch["inch"], inch["name"], inch["len"], inch["len1"], inch["num"], inch["typed"]) == (True, "in", "1.000 in", "0.50 in", "0.050", 1)
    assert inch["toMm"] == pytest.approx(50.8)
    assert inch["text"] == ("wall 0.024 in thick (limit 0.031 in) over 12.5 mm² of lid; overlap 3 mm³; 0.197 in deep; -0.100 in; 1.181 in."), \
        "lengths are converted; an area and a volume are left as written"
    assert inch["feature"] == "hole Ø0.236 in, 0.394 in long, axis Z" and inch["plain"] == "curved surface"
    assert inch["none"] == "" and inch["empty"] == ""
    assert got["told"] == ["in", "mm"] and got["back"] == "mm", "told once per change; anything that is not inches is mm"


def test_a_feature_is_described_in_both_units(tmp_path):
    pytest.importorskip("manifold3d")
    import manifold3d as m3
    solid = m3.Manifold.cube([50.8, 25.4, 12.7]) - m3.Manifold.cylinder(12.7, 3.175, 3.175, 48).translate([10, 10, 0])
    top, hole, edge = ask(tmp_path, solid, ((40, 20, 12.7), (0, 0, 1)), ((10 + 3.175, 10, 6), (-1, 0, 0)), ((25, 0, 12.7), (0, 0, 1), 0.5))
    assert "50.8 × 25.4 across, at z 12.7" in top["text"] and "2 in × 1 in across, at z 0.5 in" in top["text_in"]
    assert hole["text"].startswith("hole Ø6.35, 12.7 long") and hole["text_in"].startswith("hole Ø0.25 in, 0.5 in long, axis Z")
    assert "50.8 long" in edge["text"] and "straight edge, 2 in long, along X" in edge["text_in"]
    assert (top["min"][2], hole["d_mm"], edge["length_mm"]) == (12.7, 6.35, 50.8), "the numbers stay mm"


def test_the_hook_says_what_was_typed_in_inches(tmp_path):
    fb = tmp_path / "out" / "feedback"
    fb.mkdir(parents=True)
    end = lambda z: {"part": "base", "model_mm": [1, 2, z]}
    (fb / "marks-20260101-120000.json").write_text(json.dumps({"received": "now", "pins": [], "measurements": [
        {"n": 1, "distance_mm": 28, "from": end(30), "to": end(2), "target": {"of": "distance", "what": "spot to spot", "now_mm": 28, "want_mm": 25.4, "typed": "1 in"}},
        {"n": 2, "distance_mm": 28, "from": end(30), "to": end(2), "target": {"of": "distance", "what": "spot to spot", "now_mm": 28, "want_mm": 25}}]}), encoding="utf-8")
    out = subprocess.run([sys.executable, "-m", "studio.pending_marks", "--project", str(tmp_path)], cwd=REPO, capture_output=True, text=True, encoding="utf-8").stdout
    assert "SHOULD BE 25.4 mm (typed as 1 in) spot to spot (now 28)" in out
    assert "SHOULD BE 25 mm spot to spot (now 28)" in out, "typed in mm reads as before"
