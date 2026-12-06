"""Export the model for the viewer: one binary STL per part plus out/view/manifest.json.

    python -m studio.export [--project DIR] [--force]

Each part is exported at rest, in the model's own coordinates, by running the manifest's source file with
-D part="<name>". The viewer poses the meshes itself, so a spot clicked in the viewer is always an OpenSCAD
coordinate. Values written as "$name" in studio.json are filled in from the model: the .scad file prints them
with echo(str("STUDIO ", name, "=", value)), so pivots and sizes are defined once, in OpenSCAD.

Nothing is re-exported while the model folder is unchanged (content hash), unless --force.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from . import locate
from .project import ManifestError, Project, args
from .scadrun import scad

ECHO = re.compile(r'^ECHO: "STUDIO (\w+)=(.*)"\r?$', re.M)


def model_hash(pr):
    h = hashlib.sha1(str(locate.openscad().path).encode())
    for f in sorted(pr.model.rglob("*")):
        if f.is_file() and f.name != "printed.json":          # the print record (studio.printed) is not geometry
            h.update(f.relative_to(pr.model).as_posix().encode())
            h.update(f.read_bytes())
    return h.hexdigest()


def _defines(m, part):
    d = {m.get("selector", "part"): part.get("select", part["name"]), **m.get("defines", {}), **part.get("defines", {})}
    out = []
    for k, v in d.items():
        out += ["-D", f"{k}={json.dumps(v)}"]
    return out


def _resolve(v, values, where):
    if isinstance(v, str) and v.startswith("$"):
        if v[1:] not in values:
            raise ManifestError(f'{where}: "{v}" is not printed by the model. Add ["{v[1:]}", {v[1:]}] to the '
                                f"studio_values list in the .scad file. Printed: {', '.join(sorted(values)) or 'nothing'}")
        return values[v[1:]]
    if isinstance(v, dict):
        return {k: _resolve(x, values, f"{where}.{k}") for k, x in v.items()}
    if isinstance(v, list):
        return [_resolve(x, values, where) for x in v]
    return v


def export(pr, force=False, log=print):
    """Bring out/view up to date. Returns (resolved manifest, list of part names whose mesh changed)."""
    m = pr.manifest()
    pr.view.mkdir(parents=True, exist_ok=True)
    state_file = pr.view / "state.json"
    state = json.loads(state_file.read_text()) if state_file.exists() else {}
    h = model_hash(pr)
    names = [p["name"] for p in m["parts"]]
    if not force and state.get("hash") == h and all((pr.view / f"{n}.stl").exists() for n in names) \
            and (pr.view / "manifest.json").exists():
        return pr.resolved(), []

    # A failed export must not take the last good meshes with it, so parts are built in a folder of their own
    # and moved in at the end. The folder is per process: the viewer server and a tool may export at the same time.
    for old in pr.view.glob("new*"):
        if old.is_dir() and time.time() - old.stat().st_mtime > 600:
            shutil.rmtree(old, ignore_errors=True)
    tmp = pr.view / f"new-{os.getpid()}"
    tmp.mkdir(exist_ok=True)

    def one(part):
        dst = tmp / f"{part['name']}.stl"
        t = time.time()
        r = scad(["--export-format", "binstl", "-o", dst, *_defines(m, part), pr.source(m, part)])
        log(f"  {part['name']}: {dst.stat().st_size // 1024} kB, {time.time() - t:.1f} s")
        return part["name"], hashlib.sha1(dst.read_bytes()).hexdigest()[:12], r.log

    log(f"exporting {len(names)} part(s) with OpenSCAD {locate.openscad().version}")
    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(one, m["parts"]))
    values = {}
    for k, v in ECHO.findall(results[0][2]):
        try:
            values[k] = json.loads(v)
        except ValueError:
            values[k] = v
    undef = [k for k, v in values.items() if v == "undef" or v is None]
    if undef:
        raise ManifestError(f"the model prints undef for: {', '.join(undef)} (a variable used before it is defined?)")
    out = _resolve(m, values, "studio.json")
    for jid, j in out.get("joints", {}).items():       # limits written as "$name" could not be checked before now
        ok = all(isinstance(j.get(k, 0), (int, float)) and not isinstance(j.get(k, 0), bool) for k in ("min", "max", "rest"))
        if not ok or not j["min"] <= j.get("rest", j["min"]) <= j["max"]:
            raise ManifestError(f"joint {jid}: with the model's values its limits are min {j.get('min')!r}, max {j.get('max')!r}, "
                                f"rest {j.get('rest', j.get('min'))!r}: they must be numbers with min <= rest <= max")
    hashes = {n: s for n, s, _ in results}
    for n in names:
        (tmp / f"{n}.stl").replace(pr.view / f"{n}.stl")
    shutil.rmtree(tmp, ignore_errors=True)
    for p in out["parts"]:
        p["mesh"] = f"/view/{p['name']}.stl?v={hashes[p['name']]}"
        fil = out.get("filaments", {}).get(p.get("filament"), {})
        if "color" not in p and fil.get("color"):          # a part with no colour of its own shows its filament's
            p["color"] = fil["color"]
    try:                                               # net colours for the viewer: a help, never the reason an export fails
        from . import nets
        nets.write(pr, out)
    except Exception as e:
        log(f"  note: no net colours for the viewer ({str(e).splitlines()[0] if str(e) else type(e).__name__})")
    out["values"] = values
    out["built"] = int(time.time())
    (pr.view / "manifest.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    changed = [n for n in names if state.get("parts", {}).get(n) != hashes[n]]
    state_file.write_text(json.dumps({"hash": h, "parts": hashes}))
    for f in pr.view.glob("*.stl"):                    # parts that were removed from the manifest
        if f.stem not in names:
            f.unlink()
    try:                                               # the first export is what studio.changes first compares with
        from . import changes
        changes.ensure_base(pr)
    except Exception:
        pass
    return out, changed


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("--force", action="store_true", help="re-export even if the model folder is unchanged")
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        _, changed = export(pr, a.force)
    except Exception as e:
        print(f"EXPORT FAILED\n{e}", file=sys.stderr)
        return 1
    print(f"out/view up to date ({len(changed)} mesh(es) changed)" if changed else "out/view up to date (no change)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
