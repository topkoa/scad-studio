"""3MF plate files: valid packages, every piece in place, every part carrying its filament."""
import json
import zipfile
from xml.etree import ElementTree

import pytest

from conftest import needs_openscad, template_model, tool

trimesh = pytest.importorskip("trimesh")


def box(size, at):
    return trimesh.creation.box(extents=size, transform=trimesh.transformations.translation_matrix(at))


def test_write_then_read_gives_back_pieces_materials_and_places(tmp_path):
    from studio import threemf
    f = tmp_path / "t.3mf"
    materials = {"blue": {"name": 'Blue "sky" <PLA> & co', "color": "#6ea8d8"}, "soft": {"name": "TPU", "color": "#abc"}}
    pieces = [{"name": "Lid", "parts": [{"name": "lid", "material": "blue", "mesh": box([10, 20, 2], (50, 60, 1))},
                                         {"name": "pad", "material": "soft", "mesh": box([4, 4, 1], (50, 60, 2.5))}]},
              {"name": "Pin & <head>", "parts": [{"name": "Pin & <head>", "material": None, "mesh": box([3, 3, 30], (100, 100, 15))}]}]
    threemf.write(f, "Title & <more>", materials, pieces)
    got = threemf.read(f)
    assert got["title"] == "Title & <more>"
    assert got["materials"] == [{"name": 'Blue "sky" <PLA> & co', "color": "#6EA8D8FF"}, {"name": "TPU", "color": "#AABBCCFF"}]
    assert [p["name"] for p in got["pieces"]] == ["Lid", "Pin & <head>"]
    lid, pad = got["pieces"][0]["parts"]
    assert (lid["material"], pad["material"], got["pieces"][1]["parts"][0]["material"]) == ('Blue "sky" <PLA> & co', "TPU", None)
    assert lid["vertices"] == 8 and lid["triangles"] == 12                     # shared vertices, not three per triangle
    assert lid["bounds"] == [[45, 50, 0], [55, 70, 2]]

    with zipfile.ZipFile(f) as z:                                              # the package parts a 3MF reader looks for
        assert z.namelist()[:1] == ["[Content_Types].xml"]
        for name in ("[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"):
            ElementTree.fromstring(z.read(name))
        assert b"/3D/3dmodel.model" in z.read("_rels/.rels")


def test_another_reader_agrees(tmp_path):
    """trimesh reads 3MF with lxml: an independent check that the file is what the format says."""
    pytest.importorskip("lxml")
    pytest.importorskip("networkx")
    from studio import threemf
    f = tmp_path / "t.3mf"
    threemf.write(f, "t", {"a": {"name": "A", "color": "#ff0000"}},
                  [{"name": "two", "parts": [{"name": "one", "material": "a", "mesh": box([10, 20, 2], (50, 60, 1))},
                                             {"name": "other", "material": "a", "mesh": box([4, 4, 1], (50, 60, 2.5))}]}])
    scene = trimesh.load(f)
    lo, hi = scene.bounds
    assert [round(float(v), 3) for v in lo] == [45, 50, 0] and [round(float(v), 3) for v in hi] == [55, 70, 3]
    assert sum(len(g.faces) for g in scene.geometry.values()) == 24
    assert all(g.is_watertight for g in scene.geometry.values())


@needs_openscad
@template_model
def test_every_plate_gets_a_3mf_that_matches_its_stl_files(exported):
    from studio import threemf
    pr = exported(".")
    tool("plates", "--mix", project=pr).ok()
    plan = json.loads((pr / "out" / "print" / "plates" / "plates.json").read_text(encoding="utf-8"))
    bed = plan["bed"]
    assert plan["plates"]
    for plate in plan["plates"]:
        got = threemf.read(pr / "out" / "print" / "plates" / plate["threemf"])
        assert len(got["pieces"]) == len(plate["pieces"])
        assert sorted(m["name"] for m in got["materials"]) == sorted(f["label"] for f in plate["files"])
        by_material = {}
        for piece in got["pieces"]:
            for part in piece["parts"]:
                lo, hi = part["bounds"]
                assert lo[0] >= 0 and lo[1] >= 0 and lo[2] > -0.05 and hi[0] <= bed[0] and hi[1] <= bed[1] and hi[2] <= bed[2]
                by_material[part["material"]] = by_material.get(part["material"], 0) + part["triangles"]
        for f in plate["files"]:                                               # the same geometry as the STL of that filament
            stl = trimesh.load_mesh(pr / "out" / "print" / "plates" / f["file"], process=False)
            assert by_material[f["label"]] == len(stl.faces)
    multi = [p for plate in plan["plates"] for p in threemf.read(pr / "out" / "print" / "plates" / plate["threemf"])["pieces"]
             if len(p["parts"]) > 1]
    assert multi, "the hinged box has two-filament objects: they must arrive as grouped parts"
    assert all(len({part["material"] for part in p["parts"]}) > 1 for p in multi)
