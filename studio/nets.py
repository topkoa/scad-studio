"""Which net each piece of a conductive part belongs to, triangle by triangle, so the viewer can colour them.

A conductive part often holds several nets (one "traces" part for all the wiring). Its mesh falls into
separate bodies; a body belongs to the net that has a pad on it. The exporter writes the answer next to each
mesh as out/view/<part>.nets.json:

    {"nets": [{"name": "led_plus", "kind": "led", "color": "#e6194b"}, ...],
     "faces": [0, 0, 1, -1, ...]}        one entry per triangle of the STL, in file order: an index into "nets",
                                         or -1 for conductor that no net's pad sits on

Needs numpy and trimesh; without them the viewer simply has no net colours.
"""
import hashlib
import json

PALETTE = ["#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4", "#42d4f4", "#f032e6", "#bfef45", "#fabed4", "#469990"]


def point_to_triangles(np, p, tris):
    """Distance from one point to each triangle (n x 3 x 3)."""
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]

    def to_segment(u, v):
        d = v - u
        t = np.clip(((p - u) * d).sum(1) / np.maximum((d * d).sum(1), 1e-30), 0, 1)
        return np.linalg.norm(p - (u + t[:, None] * d), axis=1)

    v0, v1, v2 = b - a, c - a, p - a
    d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
    d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
    den = d00 * d11 - d01 * d01
    ok = np.abs(den) > 1e-30
    den = np.where(ok, den, 1)
    v = (d11 * d20 - d01 * d21) / den
    w = (d00 * d21 - d01 * d20) / den
    inside = ok & (v >= 0) & (w >= 0) & (v + w <= 1)
    n = np.cross(v0, v1)
    plane = np.abs((v2 * n).sum(1)) / np.maximum(np.linalg.norm(n, axis=1), 1e-30)
    edges = np.minimum(np.minimum(to_segment(a, b), to_segment(b, c)), to_segment(c, a))
    return np.where(inside, plane, edges)


def bodies(np, trimesh, tris):
    """A body number for each triangle: triangles joined through shared edges are one body."""
    flat = tris.reshape(-1, 3)
    mesh = trimesh.Trimesh(flat, np.arange(len(flat)).reshape(-1, 3), process=False)
    mesh.merge_vertices()
    return trimesh.graph.connected_component_labels(mesh.face_adjacency, node_count=len(mesh.faces))


def face_nets(pr, m):
    """{part name: {"nets": [...], "faces": [...]}} for every part that carries a net. `m`: the resolved manifest."""
    import numpy as np
    import trimesh
    nets = m.get("nets") or []
    out = {}
    for part in sorted({n for net in nets for n in net.get("parts", [])}):
        f = pr.view / f"{part}.stl"
        if not f.exists():
            continue
        tris = np.asarray(trimesh.load_mesh(f, process=False).triangles, float)
        if not len(tris):
            continue
        body = bodies(np, trimesh, tris)
        faces = np.full(len(tris), -1, int)
        listed = []
        for net in nets:
            if part not in net.get("parts", []):
                continue
            k = len(listed)
            listed.append({"name": net["name"], "kind": net.get("kind"), "color": net.get("color") or PALETTE[len(listed) % len(PALETTE)]})
            for pad in net.get("pads", []):
                at = pad.get("at")
                if not (isinstance(at, list) and len(at) == 3):
                    continue
                d = point_to_triangles(np, np.array(at, float), tris)
                near = int(d.argmin())
                if d[near] > max(float(pad.get("r", 1.5)), 1.5) + 1.0:      # the pad is not on this part (the check says so)
                    continue
                mine = body == body[near]
                faces[mine & (faces == -1)] = k                             # a body two nets claim keeps the first: a short
        out[part] = {"nets": listed, "faces": faces.tolist()}
    return out


def write(pr, m):
    """Write out/view/<part>.nets.json and put its address on each part of the manifest. Never fails the export."""
    for old in pr.view.glob("*.nets.json"):
        old.unlink()
    if not m.get("nets"):
        return
    try:
        found = face_nets(pr, m)
    except ImportError:
        return
    for p in m["parts"]:
        data = found.get(p["name"])
        if data:
            text = json.dumps(data, separators=(",", ":"))
            (pr.view / f"{p['name']}.nets.json").write_text(text, encoding="utf-8")
            p["nets"] = f"/view/{p['name']}.nets.json?v={hashlib.sha1(text.encode()).hexdigest()[:12]}"
