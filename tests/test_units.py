"""Pieces that can be tested without a model: the OpenSCAD runner, mesh import, the viewer server."""
import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

import pytest

from conftest import REPO, needs_openscad, tool


# ---------- the OpenSCAD runner: every way OpenSCAD fails quietly must become an error ----------
@needs_openscad
def test_scadrun_refuses_what_openscad_lets_through(tmp_path):
    from studio.scadrun import ScadError, scad
    good = tmp_path / "good.scad"
    good.write_text("size = 10;\ncube(size);\n", encoding="utf-8")
    out = tmp_path / "o.stl"
    scad(["-o", out, good])
    assert out.exists()

    with pytest.raises(ScadError):                           # unknown -D variable: OpenSCAD only warns
        scad(["-o", out, "-D", "sizee=20", good])
    assert not out.exists(), "the old output must not survive a failed run"

    bad = tmp_path / "bad.scad"
    bad.write_text("cube(10;\n", encoding="utf-8")
    with pytest.raises(ScadError):                           # parse error: OpenSCAD exits 0
        scad(["-o", out, bad])

    missing = tmp_path / "missing.scad"
    missing.write_text("include <nothing_here.scad>\ncube(1);\n", encoding="utf-8")
    with pytest.raises(ScadError):
        scad(["-o", out, missing])

    empty = tmp_path / "empty.scad"
    empty.write_text("difference() { cube(1); cube(2); }\n", encoding="utf-8")
    with pytest.raises(ScadError):
        scad(["-o", out, empty])
    assert scad(["-o", out, empty], allow_empty=True).empty


# ---------- manifest validation ----------
def base_manifest():
    return {"parts": [{"name": "a"}, {"name": "b", "parent": "a",
                                      "joint": {"id": "j", "type": "revolute", "origin": [0, 0, 0], "axis": [0, 0, 1]}}],
            "joints": {"j": {"min": 0, "max": 90}}}


def test_valid_manifest_passes():
    from studio.project import validate
    validate(base_manifest())


@pytest.mark.parametrize("change", [
    lambda m: m.update(parts=[]),
    lambda m: m["parts"].append({"name": "a"}),
    lambda m: m["parts"][0].update(parent="b"),
    lambda m: m["parts"][1]["joint"].update(type="twist"),
    lambda m: m["parts"][1]["joint"].update(axis=[0, 1]),
    lambda m: m["joints"]["j"].update(rest=200),
    lambda m: m.update(cables=[{"name": "c"}]),
])
def test_invalid_manifest_is_refused(change):
    from studio.project import ManifestError, validate
    m = base_manifest()
    change(m)
    with pytest.raises(ManifestError):
        validate(m)


# ---------- mesh import ----------
def test_mesh_prep_scales_places_and_records(tmp_path):
    trimesh = pytest.importorskip("trimesh")
    (tmp_path / "model").mkdir()
    (tmp_path / "model" / "studio.json").write_text(json.dumps({"parts": [{"name": "a"}]}), encoding="utf-8")
    src = tmp_path / "thing.stl"
    box = trimesh.creation.box(extents=[1, 2, 3])
    box.apply_translation([5, 5, 5])
    box.export(src)
    assert "closed" in tool("mesh", "info", src, project=tmp_path).ok().out.lower()
    tool("mesh", "prep", src, "--name", "thing", "--source", "made in a test", "--license", "CC0", "--units", "in",
         "--center", "--floor", project=tmp_path).ok()
    got = trimesh.load(tmp_path / "model" / "mesh" / "thing.stl")
    assert got.is_watertight
    assert [round(float(x), 1) for x in got.extents] == [25.4, 50.8, 76.2]
    assert abs(float(got.bounds[0][2])) < 1e-6 and abs(float(got.centroid[0])) < 1e-3
    sources = (tmp_path / "model" / "mesh" / "SOURCES.md").read_text(encoding="utf-8")
    assert "CC0" in sources and "made in a test" in sources


def test_mesh_prep_needs_a_licence(tmp_path):
    trimesh = pytest.importorskip("trimesh")
    (tmp_path / "model").mkdir()
    (tmp_path / "model" / "studio.json").write_text(json.dumps({"parts": [{"name": "a"}]}), encoding="utf-8")
    src = tmp_path / "thing.stl"
    trimesh.creation.box(extents=[1, 2, 3]).export(src)
    tool("mesh", "prep", src, "--source", "somewhere", project=tmp_path).fails()


# ---------- marks ----------
def test_marks_are_saved_cleaned_and_listed(tmp_path):
    from studio.server import save_marks
    fb = tmp_path / "out" / "feedback"
    body = {"pins": [{"n": 1, "part": "lid", "model_mm": [1, 2, 3], "note": "thicker here"}], "evil": "x" * 10}
    rel = save_marks(fb, json.dumps(body), "this PC")
    saved = json.loads((tmp_path / rel).read_text(encoding="utf-8"))
    assert saved["pins"][0]["note"] == "thicker here" and "evil" not in saved
    for wrong in ({"pins": []}, {"pins": [{"note": "no number"}]}, {"pins": [{"n": 1}], "image": "data:text/html;base64,AAAA"}):
        with pytest.raises(ValueError):
            save_marks(fb, json.dumps(wrong), "this PC")
    with pytest.raises(ValueError):
        save_marks(fb, '{"pins": [{"n": 1, "x": NaN}]}', "this PC")

    r = tool("pending_marks", project=tmp_path).ok()
    assert "thicker here" in r.out and "lid" in r.out
    tool("pending_marks", "--done", "all", project=tmp_path).ok()
    assert tool("pending_marks", project=tmp_path).ok().out.strip() == ""


# ---------- the viewer server ----------
def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _get(url, host=None, data=None, origin=None, ctype="application/json"):
    headers = {"Host": host} if host else {}
    if origin:
        headers["Origin"] = origin
    if data is not None and ctype:
        headers["Content-Type"] = ctype
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


@needs_openscad
def test_server_serves_the_model_and_takes_marks(exported):
    pr = exported("examples/waver")
    port = _free_port()
    p = subprocess.Popen([sys.executable, "-m", "studio.server", "--project", str(pr), "--port", str(port), "--no-watch"],
                         cwd=REPO, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(120):
            try:
                if _get(base + "/api/manifest")[0] == 200:
                    break
            except OSError:
                pass
            assert p.poll() is None, "the server stopped"
            time.sleep(0.5)
        code, body = _get(base + "/api/manifest")
        m = json.loads(body)
        assert code == 200 and m["name"] == "waver" and m["export_error"] is None
        assert _get(base + "/")[0] == 200
        assert _get(base + "/view/base.stl")[0] == 200
        assert _get(base + "/view/../../model/studio.json")[0] in (403, 404)
        assert _get(base + "/api/manifest", host="evil.example")[0] == 403          # DNS rebinding guard
        state = json.loads(_get(base + "/api/state")[1])
        assert state["error"] is None and "arm_servo" in state["actuators"]

        marks = json.dumps({"pins": [{"n": 1, "part": "arm", "model_mm": [0, 0, 0], "note": "test"}]}).encode()
        code, body = _get(base + "/api/marks", data=marks)
        assert code == 200 and (pr / json.loads(body)["saved"]).exists()
        assert _get(base + "/api/marks", data=b'{"pins": []}')[0] == 400

        # A page on another website must not be able to write marks (which Claude reads as the user's) or drive the rig.
        saved = lambda: sorted(f.name for f in (pr / "out" / "feedback").glob("marks-*"))
        before, here = saved(), f"http://127.0.0.1:{port}"
        for route, payload in (("/api/marks", marks), ("/api/input", b'{"id": "wave", "value": true}'),
                               ("/api/mode", b'{"mode": "manual"}'), ("/api/actuator", b'{"arm_servo": 10}')):
            for origin in ("https://evil.example", "null", f"http://127.0.0.1:{port + 1}", f"http://evil.example:{port}"):
                assert _get(base + route, data=payload, origin=origin)[0] == 403, f"{route} from {origin}"
            for ctype in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data; boundary=x", None):
                assert _get(base + route, data=payload, ctype=ctype)[0] == 415, f"{route} sent as {ctype}"
            assert _get(base + route, data=payload, origin="https://evil.example", ctype="text/plain")[0] == 403
            assert _get(base + route, data=payload, origin=here, ctype="text/plain")[0] == 415
        assert saved() == before, "nothing was written by the refused requests"
        assert json.loads(_get(base + "/api/state")[1])["mode"] != "manual", "and the rig was not touched"
        assert _get(base + "/api/marks", data=marks, origin=here, ctype="application/json; charset=utf-8")[0] == 200     # the viewer's own
        assert len(saved()) > len(before)
        assert _get(base + "/api/mode", data=b'{"mode": "manual"}', origin=here)[0] == 200
        assert json.loads(_get(base + "/api/state")[1])["mode"] == "manual"
    finally:
        p.terminate()
        p.wait(timeout=20)


def test_a_variable_is_only_called_unknown_when_that_is_certain(tmp_path):
    from studio.scadrun import unknown_defines
    (tmp_path / "dims.scad").write_text("width = 3;\n", encoding="utf-8")
    main = tmp_path / "main.scad"
    main.write_text("include <dims.scad>\npart = 1;\nif (part == 2) cube(width);\n", encoding="utf-8")
    known = lambda *names: unknown_defines([a for n in names for a in ("-D", f"{n}=1")] + [str(main)])
    assert known("part", "width", "$fn") == []
    assert known("part", "widht") == ["widht"]
    assert known("cube") == ["cube"]                         # used, never assigned
    main.write_text("include <some_library/std.scad>\npart = 1;\n", encoding="utf-8")
    assert known("anything") == [], "an include that cannot be read from here may define it"


def test_screw_joint_turns_and_advances():
    np = pytest.importorskip("numpy")
    from studio.check import joint_matrix
    j = {"type": "screw", "origin": [5, 0, 0], "axis": [0, 0, 2], "lead": 3}
    assert np.allclose(joint_matrix(np, j, 0), np.eye(4))
    one = joint_matrix(np, j, 360)
    assert np.allclose(one[:3, :3], np.eye(3), atol=1e-9) and np.allclose(one[:3, 3], [0, 0, 3])
    quarter = joint_matrix(np, j, 90) @ np.array([6, 0, 0, 1.0])               # a point 1 mm from the axis
    assert np.allclose(quarter[:3], [5, 1, 0.75])
    plain = joint_matrix(np, {**j, "type": "revolute"}, 90) @ np.array([6, 0, 0, 1.0])
    assert np.allclose(plain[:3], [5, 1, 0])


# ---------- showcase: one camera for the whole animation, with everything in the picture and little wasted ----------
@pytest.mark.parametrize("fixed", [True, False])
def test_showcase_camera_keeps_every_frame_in_the_picture(fixed):
    np = pytest.importorskip("numpy")
    from studio.showcase import camera_axes, frame_all
    rng = np.random.default_rng(1)
    size = (420, 300)
    shots = []
    for i in range(12):                                       # a long thing off to one side that swings as the frames go
        pts = rng.random((200, 3)) * [150, 20, 30] + [40, 0, 10 * i]
        shots.append(((60, 0, 30 if fixed else 30 * i), pts))
    centre, distance = frame_all(shots, size, fixed=fixed)
    half = np.tan(np.radians(22.5 / 2))
    fullest = 0.0
    for angles, pts in shots:
        seen = (pts - centre) @ camera_axes(np, angles).T
        depth = distance - seen[:, 2]
        assert (depth > 0).all()
        across, up = np.abs(seen[:, 0]) / depth / (half * size[0] / size[1]), np.abs(seen[:, 1]) / depth / half
        assert across.max() <= 0.9 + 1e-6 and up.max() <= 0.9 + 1e-6, "something is outside the picture"
        fullest = max(fullest, across.max(), up.max())
    assert fullest > 0.89, "the camera is further away than it needs to be"
