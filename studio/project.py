"""A project folder (model/, out/, optional control/) and its manifest, model/studio.json.

The manifest is the one place that lists parts, colours, joints, explode vectors, actuators and inputs. The
exporter, viewer, checks, print prep and simulator all read it. See docs/MANIFEST.md.
"""
import argparse
import json
import re
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parent.parent
NAME = re.compile(r"^[a-z][a-z0-9_]*$")


class ManifestError(ValueError):
    pass


class Project:
    def __init__(self, path="."):
        self.root = Path(path).resolve()
        self.model = self.root / "model"
        self.out = self.root / "out"
        self.view = self.out / "view"
        self.feedback = self.out / "feedback"
        self.manifest_path = self.model / "studio.json"

    def manifest(self):
        if not self.manifest_path.exists():
            raise ManifestError(f"no manifest: {self.manifest_path}")
        try:
            m = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        except ValueError as e:
            raise ManifestError(f"model/studio.json is not valid JSON: {e}") from None
        validate(m)
        for part in [None, *m["parts"]]:                    # a source outside the project is refused here, before any tool runs
            self.source(m, part)
        return m

    def resolved(self):
        """The exported manifest (out/view/manifest.json): "$name" values filled in from OpenSCAD."""
        p = self.view / "manifest.json"
        if not p.exists():
            raise ManifestError("nothing exported yet: run python -m studio.export")
        return json.loads(p.read_text(encoding="utf-8"))

    def source(self, m, part=None):
        """The .scad file a part (or the model) is built from. It has to be inside the project folder: a manifest
        that came with someone else's model must not point OpenSCAD at other files on this computer."""
        given = (part or {}).get("source") or m.get("source", "model/parts.scad")
        who = f'part {part.get("name")!r}' if part and part.get("source") else "the model"
        _need(isinstance(given, str), f'"source" of {who} must be a file name, not {given!r}')
        f = (self.root / given).resolve()
        _need(f.is_relative_to(self.root), f'"source" of {who} is outside the project folder: {given!r}')
        return f


def follow(c, x):
    """The value of a coupled joint when the joint it follows is at x: x * ratio + offset, or, with a "table" of
    [x, y] points, the y read off it (straight lines between points, held flat past the ends; "period" wraps x)."""
    table = c.get("table")
    if not table:
        return x * c.get("ratio", 1) + c.get("offset", 0)
    if c.get("period"):
        x = table[0][0] + (x - table[0][0]) % c["period"]
    if x <= table[0][0]:
        return table[0][1]
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return table[-1][1]


def _need(cond, msg):
    if not cond:
        raise ManifestError("model/studio.json: " + msg)


def _vec(v, what):
    ok = isinstance(v, str) and v.startswith("$") or (
        isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v))
    _need(ok, f'{what} must be [x, y, z] or a "$scad_value" reference, not {v!r}')


def _num(v):
    return (isinstance(v, (int, float)) and not isinstance(v, bool)) or (isinstance(v, str) and v.startswith("$"))


def validate(m):
    _need(isinstance(m, dict), "must be an object")
    parts = m.get("parts")
    _need(isinstance(parts, list) and parts, '"parts" must be a non-empty list')
    names = [p.get("name") for p in parts]
    for n in names:
        _need(isinstance(n, str) and NAME.match(n), f"part name {n!r} must be lower_snake_case")
    _need(len(set(names)) == len(names), "part names must be unique")
    joints = m.get("joints", {})
    _need(isinstance(joints, dict), '"joints" must be an object')
    for jid, j in joints.items():
        _need(NAME.match(jid), f"joint id {jid!r} must be lower_snake_case (it is also an OpenSCAD variable)")
        _need(isinstance(j, dict) and _num(j.get("min")) and _num(j.get("max")) and _num(j.get("rest", 0)),
              f'joint {jid}: needs "min" and "max" as numbers (or "$name" values the model prints)')
        steps = j.get("check_steps", 2)
        _need(isinstance(steps, int) and not isinstance(steps, bool) and 2 <= steps <= 1000,
              f'joint {jid}: "check_steps" must be a whole number from 2 to 1000 (positions studio.check tries through the travel)')
        if not any(isinstance(j.get(k), str) for k in ("min", "max", "rest")):      # "$name" limits are checked once the model has filled them in
            _need(j["min"] <= j["max"], f"joint {jid}: needs numeric min <= max")
            _need(j["min"] <= j.get("rest", j["min"]) <= j["max"], f"joint {jid}: rest must lie within min..max")
    for p in parts:
        n = p["name"]
        if "parent" in p:
            _need(p["parent"] in names and p["parent"] != n, f"part {n}: unknown parent {p['parent']!r}")
        if "explode" in p:
            _vec(p["explode"], f"part {n}: explode")
        several = p.get("joint") if isinstance(p.get("joint"), list) else [p["joint"]] if p.get("joint") is not None else []
        _need(not isinstance(p.get("joint"), list) or 1 <= len(several) <= 3, f'part {n}: a list of joints holds one to three')
        _need(len({j.get("id") for j in several if isinstance(j, dict)}) == len(several), f"part {n}: each joint in its list needs its own id")
        for j in several:
            _need(isinstance(j, dict) and j.get("id") in joints, f"part {n}: joint id {j.get('id') if isinstance(j, dict) else j!r} is not in \"joints\"")
            _need(j.get("type") in ("revolute", "prismatic", "screw"), f"part {n}: joint type must be revolute, prismatic or screw")
            _vec(j.get("axis"), f"part {n}: joint axis")
            if j["type"] in ("revolute", "screw"):
                _vec(j.get("origin"), f"part {n}: joint origin")
            if j["type"] == "screw":
                _need(_num(j.get("lead")) and j.get("lead") != 0,
                      f'part {n}: a screw joint needs "lead": mm moved along the axis per turn (thread pitch times starts)')
    for p in parts:                                   # no loops in the parent chain
        seen, q = set(), p
        while "parent" in q:
            _need(q["name"] not in seen, f"part {p['name']}: parent chain loops")
            seen.add(q["name"])
            q = parts[names.index(q["parent"])]
    for c in m.get("coupled", []):
        _need(c.get("joint") in joints and c.get("from") in joints, f"coupled: unknown joint in {c!r}")
        table = c.get("table")
        if isinstance(table, list):
            ok = len(table) >= 2 and all(isinstance(r, list) and len(r) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in r) for r in table)
            _need(ok and all(a[0] < b[0] for a, b in zip(table, table[1:])),
                  f'coupled {c["joint"]}: "table" must be [[x, y], ...] with at least two points and x rising')
        else:
            _need(table is None or (isinstance(table, str) and table.startswith("$")),
                  f'coupled {c["joint"]}: "table" must be a list of [x, y] points, or "$name" for one the model prints')
        _need("period" not in c or (_num(c["period"]) and (isinstance(c["period"], str) or c["period"] > 0)), f'coupled {c["joint"]}: "period" must be a positive number')
    for a in m.get("actuators", []):
        _need(NAME.match(str(a.get("id"))), f"actuator id {a.get('id')!r} must be lower_snake_case")
        r = a.get("range")
        _need(isinstance(r, list) and len(r) == 2 and r[0] < r[1], f"actuator {a['id']}: needs range [min, max]")
        if "drives" in a:
            _need(a["drives"] in joints, f"actuator {a['id']}: drives unknown joint {a['drives']!r}")
    for i in m.get("inputs", []):
        _need(NAME.match(str(i.get("id"))), f"input id {i.get('id')!r} must be lower_snake_case")
        _need(i.get("type") in ("button", "toggle", "range"), f"input {i['id']}: type must be button, toggle or range")
    for i in m.get("indicators", []):
        _need(NAME.match(str(i.get("id"))), f"indicator id {i.get('id')!r} must be lower_snake_case")
        _need(i.get("part") in names, f"indicator {i['id']}: unknown part {i.get('part')!r}")
    filaments = m.get("filaments", {})
    _need(isinstance(filaments, dict), '"filaments" must be an object: {"id": {"label", "material", "color"}}')
    for fid, f in filaments.items():
        _need(NAME.match(fid), f"filament id {fid!r} must be lower_snake_case")
        _need(isinstance(f, dict), f"filament {fid}: must be an object")
        if "slot" in f:
            _need(isinstance(f["slot"], int) and not isinstance(f["slot"], bool) and f["slot"] >= 1,
                  f"filament {fid}: slot must be a whole number from 1")
    slots = [f["slot"] for f in filaments.values() if "slot" in f]
    _need(len(set(slots)) == len(slots), "filaments: two filaments share a slot")
    by = dict(zip(names, parts))
    for p in parts:
        n = p["name"]
        if "filament" in p:
            _need(p["filament"] in filaments, f"part {n}: filament {p['filament']!r} is not in \"filaments\" "
                                               f"({', '.join(filaments) or 'none defined'})")
        if "print_with" in p:
            host = p["print_with"]
            _need(host in by and host != n, f"part {n}: print_with names unknown part {host!r}")
            _need("print_with" not in by[host], f"part {n}: print_with must name the main part of the object, "
                                                 f"but {host} is itself printed with {by[host].get('print_with')}")
            _need(by[host].get("kind") != "bought" and by[host].get("print") is not False,
                  f"part {n}: print_with names {host}, which is not printed")
    hardware = m.get("hardware", [])
    if isinstance(hardware, str):                    # "$name": the list is printed by the model
        _need(hardware.startswith("$"), '"hardware" must be a list, or "$name" for a list printed by the model')
        hardware = []
    _need(isinstance(hardware, list), '"hardware" must be a list of {"item": "M3 x 8 screw", "qty": 4}')
    access = m.get("access", [])
    _need(isinstance(access, list), '"access" must be a list')
    for a in access:
        _need(isinstance(a, dict) and isinstance(a.get("name"), str), 'access: each entry needs a "name"')
        w = f"access {a['name']!r}"
        _need(isinstance(a.get("at"), list) or (isinstance(a.get("at"), str) and a["at"].startswith("$")),
              f'{w}: "at" must be a point, a list of points, or "$name"')
        _vec(a.get("from"), f'{w}: "from" (the direction the tool comes from)')
        _need(a.get("part") is None or a["part"] in names, f"{w}: unknown part {a.get('part')!r}")
        for n in a.get("without", []):
            _need(n in names, f"{w}: \"without\" names unknown part {n!r}")
        for j in a.get("pose", {}):
            _need(j in joints, f"{w}: \"pose\" names unknown joint {j!r}")
        _need(a.get("step") is None or (isinstance(a["step"], int) and 1 <= a["step"] <= max(len(m.get("steps", [])), 1)),
              f'{w}: "step" must be the number of an assembly step, counted from 1')
    insertion = m.get("insertion", [])
    _need(isinstance(insertion, list), '"insertion" must be a list')
    for a in insertion:
        _need(isinstance(a, dict) and isinstance(a.get("name"), str), 'insertion: each entry needs a "name"')
        w = f"insertion {a['name']!r}"
        _need(isinstance(a.get("parts"), list) and a["parts"] and all(n in names for n in a["parts"]),
              f'{w}: "parts" must list the part(s) that are slid in, by name')
        if "path" in a:
            _need(isinstance(a["path"], list) and a["path"], f'{w}: "path" must be a list of offsets from home, going outward')
            for p in a["path"]:
                _vec(p, f'{w}: each "path" point')
        else:
            _vec(a.get("dir"), f'{w}: "dir" (the direction the parts come out)')
            _need(_num(a.get("distance")) and (isinstance(a["distance"], str) or a["distance"] > 0),
                  f'{w}: "distance" must be a length in mm above 0 (or "$name")')
        _need(a.get("part") is None or a["part"] in names, f"{w}: unknown part {a.get('part')!r}")
        for n in a.get("without", []):
            _need(n in names, f"{w}: \"without\" names unknown part {n!r}")
        for j in a.get("pose", {}):
            _need(j in joints, f"{w}: \"pose\" names unknown joint {j!r}")
        _need(a.get("step") is None or (isinstance(a["step"], int) and 1 <= a["step"] <= max(len(m.get("steps", [])), 1)),
              f'{w}: "step" must be the number of an assembly step, counted from 1')
    cables = m.get("cables", [])
    _need(isinstance(cables, list), '"cables" must be a list')
    for c in cables:
        _need(isinstance(c, dict) and isinstance(c.get("name"), str), 'cables: each entry needs a "name"')
        w = f"cable {c['name']!r}"
        path = c.get("path")
        _need((isinstance(path, str) and path.startswith("$")) or (isinstance(path, list) and len(path) >= 2),
              f'{w}: "path" must be a list of at least two points along the cable, or "$name"')
        for p in path if isinstance(path, list) else []:
            if isinstance(p, dict):
                _vec(p.get("at"), f'{w}: the "at" of a path point')
                _need(p.get("part") in names, f"{w}: a path point rides on unknown part {p.get('part')!r}")
            else:
                _vec(p, f"{w}: each path point")
        _need(_num(c.get("d", 2)), f'{w}: "d" must be its diameter in mm')
        for n in c.get("through", []):
            _need(n in names, f"{w}: \"through\" names unknown part {n!r}")
    _need(isinstance(m.get("connections", []), list) and all(isinstance(k, dict) for k in m.get("connections", [])),
          '"connections" must be a list of {"from", "to", "cable", "wire", "signal"}')
    nets = m.get("nets", [])
    _need(isinstance(nets, list), '"nets" must be a list')
    net_pads = {}
    for net in nets:
        _need(isinstance(net, dict) and isinstance(net.get("name"), str), 'nets: each entry needs a "name"')
        w = f"net {net['name']!r}"
        _need(net["name"] not in net_pads, f"{w}: defined twice")
        _need(isinstance(net.get("parts"), list) and net["parts"], f'{w}: needs "parts", the conductive part(s) it is made of')
        for n in net["parts"]:
            _need(n in names, f"{w}: unknown part {n!r}")
        pads = net.get("pads", [])
        _need(isinstance(pads, list), f'{w}: "pads" must be a list of {{"name", "at"}}')
        for pad in pads:
            _need(isinstance(pad, dict) and isinstance(pad.get("name"), str), f'{w}: each pad needs a "name"')
            _vec(pad.get("at"), f"{w}, pad {pad['name']}: \"at\"")
        net_pads[net["name"]] = [pad["name"] for pad in pads]
    for ld in m.get("loads", []):
        _need(isinstance(ld, dict) and isinstance(ld.get("name"), str), 'loads: each entry needs a "name"')
        _need(isinstance(ld.get("through"), list) and ld["through"], f'load {ld["name"]!r}: needs "through": [[net, from pad, to pad], ...]')
        for hop in ld["through"]:
            _need(isinstance(hop, list) and len(hop) == 3 and hop[0] in net_pads and hop[1] in net_pads[hop[0]] and hop[2] in net_pads[hop[0]],
                  f"load {ld['name']!r}: {hop!r} must be [net, from pad, to pad] with a net and pads that exist")
    for h in hardware:
        _need(isinstance(h, dict) and isinstance(h.get("item"), str) and h["item"], 'hardware: each entry needs an "item" text')
        _need(isinstance(h.get("qty", 1), int) and not isinstance(h.get("qty", 1), bool) and h.get("qty", 1) > 0,
              f"hardware {h['item']!r}: \"qty\" must be a whole number above 0")
    for where_, holder in [("", m)] + [(f"part {p['name']}: ", p) for p in parts]:
        w = holder.get("min_wall")
        _need(w is None or (isinstance(w, (int, float)) and not isinstance(w, bool) and w >= 0),
              f'{where_}"min_wall" must be a thickness in mm (0 on a part: do not measure it), not {w!r}')
    for p in parts:
        _need(isinstance(p.get("flexure", False), bool), f'part {p["name"]}: "flexure" must be true or false')
        _need(isinstance(p.get("flexible", False), bool), f'part {p["name"]}: "flexible" must be true or false')
    classes = m.get("print_settings", {})
    _need(isinstance(classes, dict) and all(isinstance(c, dict) for c in classes.values()),
          '"print_settings" must be an object: {"strong": {"label": "Strong", "walls": 4, ...}}')
    for p in parts:
        sid = p["print"].get("settings") if isinstance(p.get("print"), dict) else None
        _need(sid is None or sid in classes, f"part {p['name']}: print settings {sid!r} are not in \"print_settings\"")
    for p in parts:
        if "qty" in p:
            _need(isinstance(p["qty"], int) and not isinstance(p["qty"], bool) and p["qty"] > 0, f"part {p['name']}: \"qty\" must be a whole number above 0")
    for s in m.get("steps", []):
        for n in s.get("parts", []):
            _need(n in names, f"step {s.get('title')!r}: unknown part {n!r}")
    if m.get("control"):
        _need(isinstance(m["control"].get("module"), str), 'control: needs "module" (e.g. "control.main")')
    return m


def args(description, **extra):
    """An ArgumentParser every tool shares: --project picks the project folder (default: current folder)."""
    ap = argparse.ArgumentParser(description=description, **extra)
    ap.add_argument("--project", default=".", help="project folder holding model/ (default: current folder)")
    return ap


def subcommands(ap, **kw):
    """ap.add_subparsers(), with --project also accepted after the subcommand (tool mark x --project DIR)."""
    sub = ap.add_subparsers(**kw)
    plain = sub.add_parser

    def add_parser(*a, **k):
        sp = plain(*a, **k)
        sp.add_argument("--project", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
        return sp
    sub.add_parser = add_parser
    return sub


def size(text):
    """"1000x700" or "700" (square) -> (width, height)."""
    w, _, h = str(text).lower().partition("x")
    try:
        w, h = int(w), int(h or w)
    except ValueError:
        raise ManifestError(f"size must be WIDTHxHEIGHT or one number, not {text!r}") from None
    if not (16 <= w <= 8000 and 16 <= h <= 8000):
        raise ManifestError(f"size {text!r} is out of range (16 to 8000)")
    return w, h
