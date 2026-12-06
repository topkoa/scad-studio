"""Free-space search: a place it reports must really be free, upright or turned."""
import itertools

import pytest

from conftest import needs_openscad, tool

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")


def slot(angle_deg, half=(24.0, 5.0, 7.0), n=70, pitch=1.0):
    """A grid whose only free room is a slab turned by angle_deg about Z through the middle, and a test for
    whether a model point lies in that slab."""
    origin = np.array([-n / 2, -n / 2, -n / 2]) * pitch
    idx = np.indices((n, n, n)).reshape(3, -1).T
    pts = origin + (idx + 0.5) * pitch
    c, s = np.cos(np.radians(angle_deg)), np.sin(np.radians(angle_deg))

    def inside(p, grow=0.0):
        u, v = p[:, 0] * c + p[:, 1] * s, -p[:, 0] * s + p[:, 1] * c
        return (abs(u) <= half[0] + grow) & (abs(v) <= half[1] + grow) & (abs(p[:, 2]) <= half[2] + grow)

    free = inside(pts).reshape(n, n, n)
    margin = np.where(free, 1.0, 0.0)
    return free, origin, pitch, margin, inside


def corners(row):
    from studio.space import rotation
    R = rotation(np, row["turn"]["axis"], row["turn"]["deg"]) if row["turn"] else np.eye(3)
    half = np.array(row["size"]) / 2
    local = np.array(list(itertools.product(*[(-h, h) for h in half])))
    return local @ R.T + np.array(row["centre"])


def test_a_box_that_only_fits_turned_is_found_turned_and_really_fits():
    from studio.space import place
    free, origin, pitch, margin, inside = slot(45)
    box = [36, 4, 8]
    assert place(np, free, origin, pitch, box, margin=margin) == []                      # no upright place
    found = place(np, free, origin, pitch, box, margin=margin, turns=[("z", 15), ("z", 45), ("z", 75)])
    assert found and all(r["turn"] == {"axis": "z", "deg": 45} for r in found)
    for r in found:
        assert inside(corners(r), grow=0.05).all(), f"reported place is not inside the free slab: {r}"
        assert sorted(r["size"]) == sorted(box)


def test_upright_places_are_inside_too_and_the_scad_line_says_how_it_is_turned():
    from studio.space import place, scad_line
    free, origin, pitch, margin, inside = slot(0)
    found = place(np, free, origin, pitch, [36, 4, 8], margin=margin, turns=[("z", 45)])
    assert found and found[0]["turn"] is None
    for r in found:
        assert inside(corners(r), grow=0.05).all()
    assert "rotate" not in scad_line(found[0], "battery")
    line = scad_line({"size": [1, 2, 3], "centre": [0, 0, 0], "turn": {"axis": "y", "deg": 30}}, "battery")
    assert "rotate(a = 30, v = [0, 1, 0])" in line and line.endswith("// battery")


@pytest.mark.parametrize("axis", ["x", "y", "z"])
def test_rotation_matches_openscad(axis):
    """OpenSCAD's rotate(a, v) is right-handed: 90 degrees about Z takes +X to +Y."""
    from studio.space import rotation
    R = rotation(np, axis, 90)
    expect = {"x": ([0, 1, 0], [0, 0, 1]), "y": ([0, 0, 1], [1, 0, 0]), "z": ([1, 0, 0], [0, 1, 0])}[axis]
    assert np.allclose(R @ np.array(expect[0], float), expect[1], atol=1e-9)


@needs_openscad
def test_turned_search_on_a_model(exported):
    pr = exported("examples/controlbox")
    r = tool("space", "--box", "30", "12", "6", "--turn", "z", "30", "--no-picture", project=pr).ok()
    assert "turned 30 deg about Z" in r.out and "rotate(a = 30, v = [0, 0, 1])" in r.out
    tool("space", "--box", "30", "12", "6", "--turn", "w", project=pr).fails("--turn")
