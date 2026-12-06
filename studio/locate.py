"""Find the OpenSCAD executable. Never hardcode its path anywhere else.

Order: the OPENSCAD environment variable, "openscad" in studio.local.json (git-ignored, next to this package's
parent folder), then everything found on PATH and in the usual install folders. Among the found ones, a build
with the Manifold backend (2024 or later: far faster) wins over an old release.
"""
import functools
import glob
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parent.parent
LOCAL = STUDIO_ROOT / "studio.local.json"


@dataclass
class OpenScad:
    path: Path
    version: str
    manifold: bool


class OpenScadNotFound(RuntimeError):
    pass


def _candidates():
    if os.environ.get("OPENSCAD"):
        yield os.environ["OPENSCAD"]
    if LOCAL.exists():
        try:
            p = json.loads(LOCAL.read_text(encoding="utf-8")).get("openscad")
            if p:
                yield p
        except ValueError:
            pass
    pats = []
    if sys.platform == "win32":
        for var in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)"):
            base = os.environ.get(var)
            if base:
                pats += [f"{base}/Programs/OpenSCAD*/*/openscad.com", f"{base}/Programs/OpenSCAD*/openscad.com",
                         f"{base}/OpenSCAD*/openscad.com"]
    elif sys.platform == "darwin":
        pats += ["/Applications/OpenSCAD*.app/Contents/MacOS/OpenSCAD",
                 str(Path.home() / "Applications/OpenSCAD*.app/Contents/MacOS/OpenSCAD")]
    else:
        pats += ["/usr/bin/openscad*", "/usr/local/bin/openscad*", "/snap/bin/openscad*",
                 str(Path.home() / "Applications/OpenSCAD*.AppImage"), str(Path.home() / "bin/OpenSCAD*.AppImage")]
    for pat in pats:
        yield from sorted(glob.glob(pat), reverse=True)        # newest dated folder first
    for name in ("openscad-nightly", "openscad"):
        p = shutil.which(name)
        if p:
            yield p


def _probe(path):
    try:
        r = subprocess.run([str(path), "--version"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"(\d{4})\.(\d+)(\.\d+)?", (r.stdout or "") + (r.stderr or ""))
    if not m:
        return None
    return OpenScad(Path(path), m.group(0), int(m.group(1)) >= 2024)


def find_all():
    seen, found = set(), []
    for c in _candidates():
        key = str(Path(c)).lower()
        if key in seen or not Path(c).exists():
            continue
        seen.add(key)
        exe = _probe(c)
        if exe:
            found.append(exe)
    return found


@functools.lru_cache(maxsize=1)
def openscad():
    found = find_all()
    if not found:
        raise OpenScadNotFound(
            "OpenSCAD not found. Install a 2024+ build (Manifold backend) from https://openscad.org/downloads.html "
            "(the development snapshot), or set the OPENSCAD environment variable, or put "
            '{"openscad": "<path>"} in studio.local.json. Then run: python -m studio.doctor')
    explicit = os.environ.get("OPENSCAD")
    if explicit and found[0].path == Path(explicit):
        return found[0]
    return next((e for e in found if e.manifold), found[0])
