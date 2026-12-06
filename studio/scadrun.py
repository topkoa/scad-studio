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
                 r"variable .* not specified as parameter|Can't (open|find)).*)", re.M)
BARE = re.compile(r"^ERROR:\s*$", re.M)
EMPTY = re.compile(r"^(ERROR: *)?Current top level object is empty\.?[ \t]*$", re.M | re.I)


class ScadError(RuntimeError):
    pass


INCLUDE = re.compile(r"^\s*include\s*<([^>]+)>", re.M)


def _assigned(src, name, seen):
    """Is `name = ...` written in this file or one it includes? (-D does not reach files brought in with use.)
    Also True when an include cannot be read from here (a library on OpenSCAD's own search path): then there
    is no telling, and a variable is only called unknown when that is certain."""
    src = Path(src).resolve()
    if src in seen:
        return False
    if not src.is_file():
        return True
    seen.add(src)
    text = src.read_text(encoding="utf-8", errors="replace")
    if re.search(rf"(?<![\w$]){re.escape(name)}\s*=(?!=)", text):
        return True
    return any(_assigned(src.parent / inc.strip(), name, seen) for inc in INCLUDE.findall(text))


def unknown_defines(args):
    """Names given with -D that the model never assigns. OpenSCAD accepts those without a word, so a misspelt
    joint or selector would quietly draw the model unchanged."""
    files = [a for a in args if a.lower().endswith(".scad") and Path(a).is_file()]
    names = [args[i + 1].split("=", 1)[0].strip() for i, a in enumerate(args[:-1]) if a == "-D"]
    if not files:
        return []
    return [n for n in names if not n.startswith("$") and not _assigned(files[-1], n, set())]


def scad(args, check=True, allow_empty=False, **kw):
    exe = locate.openscad()
    args = [str(a) for a in args]
    if check:
        unknown = unknown_defines(args)
        if unknown:
            out = Path(args[args.index("-o") + 1]) if "-o" in args else None
            if out is not None and out.exists():
                out.unlink()
            raise ScadError(f"the model has no variable named {', '.join(unknown)} (given with -D): "
                            f"it must be assigned at the top level of the main file or a file it includes")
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
        said = EMPTY.sub("", r.log)             # newer builds report an empty model as an ERROR: judged below, not here
        m = BAD.search(said) or BARE.search(said)
        if m or (r.returncode != 0 and not r.empty):
            raise ScadError(f"{m.group(0).strip() if m else 'OpenSCAD failed'}\n\nOpenSCAD run: {shown}\n{r.log[-1500:]}")
        if r.empty and not allow_empty:
            raise ScadError(f"OpenSCAD produced nothing (empty model): {shown}\n{r.log[-800:]}")
        if out is not None and not out.exists() and not r.empty:
            raise ScadError(f"OpenSCAD wrote no {out.name}: {shown}\n{r.log[-1500:]}")
    return r
