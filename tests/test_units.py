"""Pieces that can be tested without a model: the OpenSCAD runner, mesh import, the viewer server."""
import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

import pytest

from conftest import REPO, edit, needs_openscad, template_model, tool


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


def test_replies_are_pinned_answered_and_handed_back(tmp_path):
    from studio import reply
    from studio.server import save_marks
    fb = tmp_path / "out" / "feedback"
    body = {"pins": [{"n": 1, "kind": "point", "part": "lid", "model_mm": [1, 2, 3], "note": "thicker here"},
                     {"n": 2, "kind": "area", "parts": [{"name": "base", "model_min_mm": [0, 0, 0], "model_max_mm": [10, 20, 30]}], "note": "all this"}],
            "measurements": [{"n": 1, "distance_mm": 3, "from": {"part": "pin", "model_mm": [7, 8, 9]}, "to": {"part": "lid", "model_mm": [7, 8, 6]}, "note": "make this 2"}]}
    stamp = save_marks(fb, json.dumps(body), "this PC").split("marks-")[1][:-len(".json")]
    tool("pending_marks", "--done", "all", project=tmp_path).ok()            # a reply finds its marks, archived or not

    tool("reply", "1", "3 mm now (lid_t)", project=tmp_path).ok()
    tool("reply", "2", "Which wall?", "--status", "question", project=tmp_path).ok()
    tool("reply", "M1", "By design", "--status", "no", project=tmp_path).ok()
    tool("reply", "--at", "base", "5", "-6", "7", "Moved this too", project=tmp_path).ok()
    by = {t["id"]: t for t in reply.read(fb)}
    one, two, m1 = by[f"{stamp}/1"], by[f"{stamp}/2"], by[f"{stamp}/M1"]
    assert one["status"] == "done" and one["part"] == "lid" and one["model_mm"] == [1, 2, 3]
    assert [m["from"] for m in one["messages"]] == ["user", "claude"] and one["messages"][0]["text"] == "thicker here"
    assert two["status"] == "question" and two["part"] == "base" and two["model_mm"] == [5, 10, 15]      # the middle of the box
    assert m1["status"] == "no" and m1["part"] == "pin" and "make this 2" in m1["messages"][0]["text"]
    note = next(t for t in by.values() if t["kind"] == "note")
    assert note["model_mm"] == [5, -6, 7] and note["status"] == "note"

    tool("reply", "9", "no such pin", project=tmp_path).fails("no pin 9")
    tool("reply", "1", "x", "--set", "marks-19990101-000000", project=tmp_path).fails("no marks")
    tool("reply", "19990101-000000/1", "x", project=tmp_path).fails("no thread")
    assert tool("pending_marks", project=tmp_path).ok().out.strip() == "", "a reply waiting for the user is not Claude's to handle"

    # The user answers one in the viewer and closes another: the hook hands the answer to Claude, until it is answered.
    for wrong in (("nope", "close", ""), (one["id"], "reopen", "  "), (one["id"], "delete", "x")):
        with pytest.raises(ValueError):
            reply.answer(fb, *wrong)
    reply.answer(fb, two["id"], "reopen", "the front one")
    reply.answer(fb, note["id"], "close")
    r = tool("pending_marks", project=tmp_path).ok()
    assert two["id"] in r.out and "the front one" in r.out and "Which wall?" in r.out and one["id"] not in r.out
    listed = tool("reply", "--list", project=tmp_path).ok().out
    assert "[open]" in listed and "Moved this too" not in listed
    tool("reply", two["id"], "Front wall is 3 mm now", project=tmp_path).ok()
    assert tool("pending_marks", project=tmp_path).ok().out.strip() == ""
    assert [m["from"] for m in reply.read(fb)[1]["messages"]] == ["user", "claude", "user", "claude"]


# ---------- what changed ----------
def test_changes_say_what_was_added_and_removed_and_where(tmp_path):
    """Without OpenSCAD: an exported model and an older copy of it, made by hand."""
    import trimesh
    from studio import changes
    from studio.project import Project
    pr = Project(tmp_path)
    base = pr.out / "changes" / "base"
    for d in (pr.view, base):
        d.mkdir(parents=True)

    def state(folder, parts, **more):
        for name, (extents, version) in parts.items():
            trimesh.creation.box(extents=extents).export(folder / f"{name}.stl")
        m = {"name": "t", "parts": [{"name": n, "mesh": f"/view/{n}.stl?v={v}"} for n, (_, v) in parts.items()], **more}
        (folder / "manifest.json").write_text(json.dumps(m), encoding="utf-8")

    state(base, {"grown": ([10, 10, 10], "a"), "same": ([5, 5, 5], "s"), "cut": ([10, 10, 10], "c"), "gone": ([3, 3, 3], "g")},
          joints={"turn": {"min": 0, "max": 90}})
    state(pr.view, {"grown": ([10, 10, 14], "b"), "same": ([5, 5, 5], "s"), "cut": ([10, 6, 10], "d"), "fresh": ([2, 2, 2], "f")},
          joints={"turn": {"min": 0, "max": 120}})
    out = changes.compare(pr, base)
    by = {r["name"]: r for r in out["parts"]}
    assert set(by) == {"grown", "cut", "fresh", "gone"}, "a part whose mesh is the same is not listed"
    assert by["grown"]["added_mm3"] == pytest.approx(400, abs=1) and not by["grown"]["removed_mm3"]
    assert sorted(q["min"][2] for q in by["grown"]["places"]) == pytest.approx([-7, 5], abs=0.01)      # a slab below, one on top
    assert by["cut"]["removed_mm3"] == pytest.approx(400, abs=1) and not by["cut"]["added_mm3"]
    assert by["fresh"]["kind"] == "new" and by["gone"]["kind"] == "gone"
    live = pr.view / "changes"
    for f in ("changes.json", "grown.added.stl", "grown.before.stl", "cut.removed.stl", "gone.before.stl"):
        assert (live / f).exists(), f
    assert not (live / "grown.removed.stl").exists() and not (live / "same.before.stl").exists()
    assert any("turn" in n and "120" in n for n in out["also"]), "a joint's new range is a change the meshes do not show"
    text = "\n".join(changes.describe(out))
    assert "grown: +400 mm3" in text and "cut: -400 mm3" in text and "fresh: new part" in text and "gone: removed" in text and "same" not in text

    # Nothing changed: the list the viewer has stays.
    state(base, {"grown": ([10, 10, 14], "b"), "same": ([5, 5, 5], "s"), "cut": ([10, 6, 10], "d"), "fresh": ([2, 2, 2], "f")},
          joints={"turn": {"min": 0, "max": 120}})
    assert changes.compare(pr, base)["parts"] == [] and (live / "grown.added.stl").exists()


@needs_openscad
@template_model
def test_changes_follow_the_model_from_one_run_to_the_next(variant):
    pr = variant(".")
    spec = pr / "model" / "spec.scad"
    tool("export", project=pr).ok()                         # the first export is the first starting point
    assert "no part changed" in tool("changes", project=pr).ok().out
    edit(spec, "tab       = [18, 6]", "tab       = [26, 6]")
    r = tool("changes", "--note", "wider tab", project=pr).ok()
    assert "lid: +144 mm3" in r.out and "base" not in r.out and "pin" not in r.out, r.out
    shown = json.loads((pr / "out" / "view" / "changes" / "changes.json").read_text(encoding="utf-8"))
    assert shown["note"] == "wider tab" and [p["name"] for p in shown["parts"]] == ["lid"]
    assert "lid: +144 mm3" in tool("changes", "--again", project=pr).ok().out, "the same starting point, asked for"
    assert "no part changed" in tool("changes", project=pr).ok().out, "otherwise the starting point moves on"
    edit(spec, "tab       = [26, 6]", "tab       = [18, 6]")
    assert "lid: -144 mm3" in tool("changes", project=pr).ok().out
    edit(spec, "tab       = [18, 6]", "tab       = [18, 6;")
    tool("changes", project=pr).fails("EXPORT FAILED")       # a model that does not build is not "no change"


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
        from studio import reply                             # one of Claude's replies, for the user to answer
        thread = reply.note(pr / "out" / "feedback", "arm", [0, 0, 0], "a note")
        assert [t["id"] for t in json.loads(_get(base + "/api/threads")[1])["threads"]] == [thread["id"]]
        for route, payload in (("/api/marks", marks), ("/api/input", b'{"id": "wave", "value": true}'),
                               ("/api/mode", b'{"mode": "manual"}'), ("/api/actuator", b'{"arm_servo": 10}'),
                               ("/api/thread", json.dumps({"id": thread["id"], "action": "reopen", "text": "not mine"}).encode()),
                               ("/api/dimension", b'{"id": "body[0]", "value": 61}')):
            for origin in ("https://evil.example", "null", f"http://127.0.0.1:{port + 1}", f"http://evil.example:{port}"):
                assert _get(base + route, data=payload, origin=origin)[0] == 403, f"{route} from {origin}"
            for ctype in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data; boundary=x", None):
                assert _get(base + route, data=payload, ctype=ctype)[0] == 415, f"{route} sent as {ctype}"
            assert _get(base + route, data=payload, origin="https://evil.example", ctype="text/plain")[0] == 403
            assert _get(base + route, data=payload, origin=here, ctype="text/plain")[0] == 415
        assert saved() == before, "nothing was written by the refused requests"
        assert json.loads(_get(base + "/api/state")[1])["mode"] != "manual", "and the rig was not touched"
        assert reply.read(pr / "out" / "feedback")[0]["status"] == "note", "nor Claude's reply answered"
        scad_file = pr / "model" / "parts.scad"
        as_it_was = scad_file.read_bytes()
        assert not (pr / "out" / "feedback" / "dimensions.json").exists(), "nor a dimension of the model changed"
        # The viewer's sliders: the one request that writes into the model. A number, into a dimension that is there.
        dims = {d["id"]: d for d in json.loads(_get(base + "/api/dimensions")[1])["dimensions"]}
        assert dims["body[0]"]["value"] == 60 and "arm_angle" not in dims and "part" not in dims
        move = lambda **body: _get(base + "/api/dimension", data=json.dumps(body).encode(), origin=here)
        try:
            for bad in ({"id": "nothing", "value": 1}, {"id": "body[0]", "value": "61"}, {"id": "body[0]", "value": True},
                        {"id": "body[0]"}, {"id": "body[9]", "value": 1}, {"id": "../studio.json", "value": 1}, {"id": "body[0]", "value": 1e9}):
                assert move(**bad)[0] == 400, bad
            assert _get(base + "/api/dimension", data=b'{"id": "body[0]", "value": NaN}', origin=here)[0] == 400
            assert scad_file.read_bytes() == as_it_was
            code, body = move(id="body[0]", value=62.5)
            assert code == 200 and json.loads(body) == {"ok": True, "from": 60.0, "value": 62.5}
            assert b"= [62.5, 40, 30];" in scad_file.read_bytes() and len(scad_file.read_bytes()) == len(as_it_was) + 2
            assert [(r["id"], r["from"], r["to"]) for r in json.loads((pr / "out" / "feedback" / "dimensions.json").read_text(encoding="utf-8"))] == [("body[0]", 60.0, 62.5)]
        finally:
            scad_file.write_bytes(as_it_was)                 # other tests use this copy of the model
            (pr / "out" / "feedback" / "dimensions.json").unlink(missing_ok=True)
        answer = lambda **body: _get(base + "/api/thread", data=json.dumps(body).encode(), origin=here)[0]
        assert answer(id="no-such", action="close") == 400 and answer(id=thread["id"], action="reopen", text="") == 400
        assert answer(id=thread["id"], action="reopen", text="not there") == 200
        assert reply.waiting(pr / "out" / "feedback")[0]["messages"][-1]["text"] == "not there"
        assert answer(id=thread["id"], action="close") == 200 and json.loads(_get(base + "/api/threads")[1])["threads"] == []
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
