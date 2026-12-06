"""Run OpenSCAD, and refuse to carry on when it failed.

OpenSCAD exits 0 even when it can't parse the file, and leaves any earlier output file where it was. A tool
that only looked for its output file would then measure yesterday's geometry, or count "no file" as "no
collision". So: the output file is removed first; afterwards the log is read for errors and for the warnings
that mean the model wasn't what the tool asked for (an unknown -D variable, a missing include); and a missing
output file is only accepted when OpenSCAD said the result was empty.

    from studio.scadrun import scad
    r = scad(["-o", out, "-D", 'part="base"', src])     # the OpenSCAD executable and backend flag are added
    r.log                   # stdout + stderr
    r.empty                 # True when OpenSCAD said "top level object is empty" (no output file written)

Every tool must call OpenSCAD through this function.
"""
import re
import subprocess
from pathlib import Path

from . import locate

BAD = re.compile(r"^(ERROR: *\S.*|.*Can't parse.*|WARNING: (Ignoring unknown (variable|function|module)|"
                 r"variable .* not specified as parameter|Can't open).*)", re.M)
BARE = re.compile(r"^ERROR:\s*$", re.M)


class ScadError(RuntimeError):
    pass


def scad(args, check=True, allow_empty=False, **kw):
    exe = locate.openscad()
    args = [str(a) for a in args]
    cmd = [str(exe.path)] + (["--backend=Manifold"] if exe.manifold else []) + args
    out = Path(args[args.index("-o") + 1]) if "-o" in args else None
    if out is not None and out.exists():
        out.unlink()
    kw.setdefault("capture_output", True)
    kw.setdefault("text", True)
    kw.setdefault("encoding", "utf-8")
    kw.setdefault("errors", "replace")
    r = subprocess.run(cmd, **kw)
    r.log = (r.stdout or "") + (r.stderr or "")
    r.empty = "top level object is empty" in r.log.lower()
    if check:
        shown = " ".join(args)
        m = BAD.search(r.log) or BARE.search(r.log)
        if m or (r.returncode != 0 and not r.empty):
            raise ScadError(f"{m.group(0).strip() if m else 'OpenSCAD failed'}\n\nOpenSCAD run: {shown}\n{r.log[-1500:]}")
        if r.empty and not allow_empty:
            raise ScadError(f"OpenSCAD produced nothing (empty model): {shown}\n{r.log[-800:]}")
        if out is not None and not out.exists() and not r.empty:
            raise ScadError(f"OpenSCAD wrote no {out.name}: {shown}\n{r.log[-1500:]}")
    return r
