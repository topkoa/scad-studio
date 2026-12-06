"""Net colours for the viewer: every triangle of a conductive part is given to the net whose pad sits on it."""
import json

import pytest

from conftest import needs_openscad, tool

np = pytest.importorskip("numpy")
trimesh = pytest.importorskip("trimesh")


def box(size, at):
    return trimesh.creation.box(extents=size, transform=trimesh.transformations.translation_matrix(at))


class FakeProject:
    def __init__(self, view):
        self.view = view


def test_distance_to_triangles_is_exact():
    from studio.nets import point_to_triangles
    tri = np.array([[[0, 0, 0], [10, 0, 0], [0, 10, 0]]], float)
    for p, want in [([2, 2, 5], 5), ([2, 2, 0], 0), ([-3, 5, 0], 3), ([5, -4, 0], 4), ([-3, -4, 0], 5), ([10, 10, 0], 50 ** 0.5)]:
        assert point_to_triangles(np, np.array(p, float), tri)[0] == pytest.approx(want)


def test_each_body_goes_to_the_net_with_a_pad_on_it(tmp_path):
    from studio.nets import face_nets
    parts = [box([30, 2, 1], (0, 0, 0)), box([30, 2, 1], (0, 10, 0)), box([5, 5, 1], (0, 30, 0))]      # two traces and a stray island
    trimesh.util.concatenate(parts).export(tmp_path / "traces.stl")
    m = {"nets": [{"name": "a", "kind": "signal", "parts": ["traces"], "pads": [{"at": [-14, 0, 0.5]}, {"at": [14, 0, 0.5]}]},
                  {"name": "b", "parts": ["traces"], "color": "#123456", "pads": [{"at": [0, 10, 0.5]}]},
                  {"name": "elsewhere", "parts": ["other"], "pads": [{"at": [0, 30, 0.5]}]}]}
    got = face_nets(FakeProject(tmp_path), m)
    assert list(got) == ["traces"]                                       # no mesh for "other": left out, not an error
    d = got["traces"]
    assert [n["name"] for n in d["nets"]] == ["a", "b"] and d["nets"][1]["color"] == "#123456"
    assert d["nets"][0]["color"].startswith("#") and d["nets"][0]["kind"] == "signal"
    assert d["faces"] == [0] * 12 + [1] * 12 + [-1] * 12                 # in the STL's own triangle order


def test_a_pad_that_is_nowhere_near_claims_nothing(tmp_path):
    from studio.nets import face_nets
    box([30, 2, 1], (0, 0, 0)).export(tmp_path / "traces.stl")
    m = {"nets": [{"name": "a", "parts": ["traces"], "pads": [{"at": [0, 50, 0]}]}]}
    assert set(face_nets(FakeProject(tmp_path), m)["traces"]["faces"]) == {-1}


@needs_openscad
def test_the_export_writes_net_colours_for_the_lightpad_and_nothing_for_a_model_without_nets(exported):
    pr = exported("examples/lightpad")
    m = json.loads((pr / "out" / "view" / "manifest.json").read_text(encoding="utf-8"))
    by_name = {p["name"]: p for p in m["parts"]}
    assert "nets" not in by_name["body"] and by_name["traces"]["nets"].startswith("/view/traces.nets.json?v=")
    d = json.loads((pr / "out" / "view" / "traces.nets.json").read_text(encoding="utf-8"))
    stl = trimesh.load_mesh(pr / "out" / "view" / "traces.stl", process=False)
    assert len(d["faces"]) == len(stl.faces)
    assert [n["name"] for n in d["nets"]] == ["touch", "led_plus", "led_minus"]
    assert set(d["faces"]) == {0, 1, 2}, "every conductor in the example belongs to one of its three nets"

    plain = exported("examples/bracket")
    assert not list((plain / "out" / "view").glob("*.nets.json"))
    assert "nets" not in json.dumps(json.loads((plain / "out" / "view" / "manifest.json").read_text(encoding="utf-8"))["parts"])
