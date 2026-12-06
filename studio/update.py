"""Bring this project's tooling up to date with the scad-studio template it was made from.

    python -m studio.update                 # show what would change (nothing is written)
    python -m studio.update --apply         # do it
    python -m studio.update --from <git url or folder>     # another copy of the template (a fork)

Only the template's own files are touched: studio/, viewer/, .claude/skills/, .claude/settings.json,
docs/patterns/, docs/MANIFEST.md, CLAUDE.md, model/art.scad, model/fasteners.scad, model/electrics.scad,
examples/, requirements.txt, .gitignore,
.gitattributes. Your model, control code, brief, log and README are never touched.

How it decides, per file, with no record of when the project was created: a file here that is identical to
*some* version of that file in the template's history has not been edited by you, so it is safe to replace.
One that matches no version was changed here: it is left alone, the template's version is put in
out/template-update/ and listed under "needs a look" for merging by hand.

Commit your work first, so the update is one reviewable change (`git diff` afterwards, `git checkout .` to undo).
"""
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

from .project import args

DEFAULT_REPO = "https://github.com/topkoa/scad-studio.git"
TEMPLATE_PATHS = ["studio", "viewer", ".claude/skills", ".claude/settings.json", "docs/patterns", "docs/MANIFEST.md",
                  "CLAUDE.md", "model/art.scad", "model/fasteners.scad", "model/electrics.scad", "model/mounts.scad", "model/threads.scad", "model/flexures.scad", "model/gears.scad", "model/drive.scad", "model/seals.scad", "examples", "tests", "requirements.txt", ".gitignore", ".gitattributes"]
SKIP_DIRS = {"__pycache__", "out", "renders", ".git"}


def _git(cwd, *a):
    r = subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(f"git {' '.join(a)} failed:\n{r.stderr.strip()}")
    return r.stdout


def blob_hash(data):
    """Git's hash for a file's content, with Windows line endings folded (so a checkout with CRLF still matches)."""
    if b"\0" not in data[:8000]:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def template_repo(root):
    f = root / "studio" / "template.json"
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8")).get("repo") or DEFAULT_REPO
        except ValueError:
            pass
    return DEFAULT_REPO


def _rm(path):
    def writable(func, p, _):
        os.chmod(p, stat.S_IWRITE)
        func(p)
    shutil.rmtree(path, onerror=writable)


def plan(root, source):
    """Clone the template and compare. Returns (clone dir, head commit, {status: [paths]})."""
    tmp = Path(tempfile.mkdtemp(prefix="scad-studio-template-"))
    _git(None, "clone", "--quiet", "--no-checkout", str(source), str(tmp))
    head = _git(tmp, "rev-parse", "HEAD").strip()
    upstream = {}                                   # path -> blob hash at HEAD
    for line in _git(tmp, "ls-tree", "-r", "HEAD", "--", *TEMPLATE_PATHS).splitlines():
        meta, path = line.split("\t", 1)
        upstream[path] = meta.split()[2]
    history = {}                                    # path -> every blob hash that file ever had
    for line in _git(tmp, "log", "--raw", "--no-abbrev", "--format=", "--", *TEMPLATE_PATHS).splitlines():
        if line.startswith(":"):
            meta, path = line.split("\t", 1)
            history.setdefault(path, set()).update(meta.split()[2:4])
    local = {}
    for p in TEMPLATE_PATHS:
        f = root / p
        files = [f] if f.is_file() else [g for g in f.rglob("*") if g.is_file() and not SKIP_DIRS & set(g.relative_to(root).parts)] \
            if f.is_dir() else []
        for g in files:
            local[g.relative_to(root).as_posix()] = blob_hash(g.read_bytes())
    out = {"update": [], "add": [], "remove": [], "conflict": [], "yours": [], "same": []}
    for path, new in upstream.items():
        if path not in local:
            out["add"].append(path)
        elif local[path] == new:
            out["same"].append(path)
        elif local[path] in history.get(path, ()):
            out["update"].append(path)
        else:
            out["conflict"].append(path)
    for path, h in local.items():
        if path not in upstream:
            (out["remove"] if h in history.get(path, ()) else out["yours"]).append(path)
    return tmp, head, out


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("--apply", action="store_true", help="write the changes (default: only show them)")
    ap.add_argument("--from", dest="source", help="template to update from: a git URL or a local folder")
    a = ap.parse_args()
    root = Path(a.project).resolve()
    if not (root / "studio" / "update.py").exists():
        print(f"{root} is not a scad-studio project (no studio/ folder)", file=sys.stderr)
        return 2
    source = a.source or template_repo(root)
    if Path(source).exists() and Path(source).resolve() == root:
        print("that is this folder: nothing to update from", file=sys.stderr)
        return 2
    try:
        tmp, head, p = plan(root, source)
    except RuntimeError as e:
        print(f"UPDATE FAILED\n{e}", file=sys.stderr)
        return 2
    try:
        print(f"template: {source} at {head[:10]}")
        labels = [("update", "will be updated (unchanged here since an earlier template version)"),
                  ("add", "new in the template"), ("remove", "removed from the template (unchanged here, so removed here too)"),
                  ("conflict", "NEEDS A LOOK: changed here and different in the template (left as it is)"),
                  ("yours", "only here (yours: left alone)")]
        for key, text in labels:
            if p[key]:
                print(f"\n{text}:")
                for f in sorted(p[key]):
                    print(f"  {f}")
        todo = len(p["update"]) + len(p["add"]) + len(p["remove"])
        if not todo and not p["conflict"]:
            print("\nalready up to date")
            return 0
        if not a.apply:
            print(f"\n{todo} file(s) would change, {len(p['conflict'])} need a look. Nothing written: run again with --apply")
            return 0
        if _dirty(root):
            print("\nnote: there are uncommitted changes here; commit first if you want the update as its own change")
        for f in p["update"] + p["add"]:
            dst = root / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(subprocess.run(["git", "show", f"HEAD:{f}"], cwd=tmp, capture_output=True, check=True).stdout)
        for f in p["remove"]:
            (root / f).unlink()
        side = root / "out" / "template-update"
        if side.exists():
            _rm(side)
        for f in p["conflict"]:
            dst = side / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(subprocess.run(["git", "show", f"HEAD:{f}"], cwd=tmp, capture_output=True, check=True).stdout)
        print(f"\n{todo} file(s) changed.")
        if p["conflict"]:
            print(f"{len(p['conflict'])} file(s) need merging by hand: the template's versions are in out/template-update/")
        print("Now run: python -m studio.doctor   and   python -m studio.check")
        return 0
    finally:
        _rm(tmp)


def _dirty(root):
    try:
        return bool(_git(root, "status", "--porcelain").strip())
    except (RuntimeError, OSError):
        return False


if __name__ == "__main__":
    sys.exit(main())
