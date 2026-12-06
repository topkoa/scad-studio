"""Bundle everything someone needs to print and build the model into one zip. Publishing it is a separate,
explicit step.

    python -m studio.release                        # out/release/<name>-<date>.zip
    python -m studio.release --tag v2 --notes "Stronger hinge"
    python -m studio.release --tag v2 --publish     # also make a GitHub release of this repository with the zip

The zip holds: print/ (one bed-ready STL per part, the filament plan, print settings), the parts sheet with
pictures, the shopping list, the assembly guide when the model has steps, the wiring table when it has cables,
and a README saying what is what. The design checks are run first; a model with problems is not bundled
unless --force.

--publish runs `gh release create` in this repository. It is refused when the working tree has uncommitted
changes, and, for a PUBLIC repository, unless --public-ok is given as well: a public release shows the model
to everyone. Nothing is ever published without --publish.
"""
import datetime
import json
import shutil
import subprocess
import sys
import zipfile

from .check import check
from .export import export
from .project import Project, args


def bundle(pr, tag, notes="", force=False, log=print):
    from . import guide, print_prep, sheet, wiring
    m, _ = export(pr, log=lambda s: None)
    problems = check(pr, log=lambda s: None, pictures=False)
    if problems and not force:
        raise SystemExit("the design checks fail, so nothing was bundled (python -m studio.check; --force to bundle anyway):\n  "
                         + "\n  ".join(problems))
    quiet = lambda s: None
    _, pp = print_prep.prep(pr, log=quiet)
    if pp and not force:
        raise SystemExit("print prep reports problems (--force to bundle anyway):\n  " + "\n  ".join(pp))
    sheet.build(pr, True, False, 1, log=quiet)
    has_guide = bool(m.get("steps"))
    if has_guide:
        guide.guide(pr, log=quiet)
    has_wiring = bool(m.get("cables") or m.get("connections"))
    if has_wiring:
        wiring.wiring(pr, log=quiet)
    name = m.get("name", "model")
    out = pr.out / "release"
    out.mkdir(parents=True, exist_ok=True)
    dst = out / f"{name}-{tag}.zip"
    files = []                                              # (file on disk, name in the zip)
    for f in sorted((pr.out / "print").glob("*")):
        if f.is_file():
            files.append((f, f"print/{f.name}"))
    for folder, into in ((pr.out / "sheet", "sheet"), (pr.out / "guide", "assembly") if has_guide else (None, None),
                         (pr.out / "wiring", "wiring") if has_wiring else (None, None)):
        if folder and folder.exists():
            files += [(f, f"{into}/{f.relative_to(folder).as_posix()}") for f in sorted(folder.rglob("*")) if f.is_file()]
    stls = [n for _, n in files if n.endswith(".stl")]
    readme = [f"# {name} {tag}", "", m.get("description", ""), ""] + ([notes, ""] if notes else []) + [
        f"Made {datetime.date.today().isoformat()}.", "",
        "- `print/`: one STL per part, already turned the right way up for the bed. Units are millimetres.",
        "- `print/filaments.md`: which file prints in which filament (when the model names filaments).",
        "- `print/settings.md`: parts that need particular print settings (when there are any).",
        "- `sheet/parts.html`: what to print, what to buy, filament weights. `sheet/buy.md`: the shopping list.",
    ] + (["- `assembly/assembly.html`: how to put it together, a picture for every step."] if has_guide else []) \
      + (["- `wiring/wiring.md`: cable lengths and what connects to what."] if has_wiring else []) \
      + ["", f"{len(stls)} print file(s): " + ", ".join(f"`{s.split('/')[-1]}`" for s in stls), ""] \
      + (["Known problems when this was bundled:", ""] + [f"- {p}" for p in problems + pp] + [""] if problems or pp else [])
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("README.md", "\n".join(readme))
        for f, arc in files:
            z.write(f, arc)
    (out / "notes.md").write_text("\n".join(readme), encoding="utf-8")
    log(f"  {dst.relative_to(pr.root).as_posix()}: {len(files) + 1} file(s), {dst.stat().st_size // 1024} kB")
    return dst, out / "notes.md"


def _run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def publish(pr, tag, zip_path, notes_path, public_ok=False, log=print):
    if not shutil.which("gh"):
        raise SystemExit("--publish needs the GitHub command line tool (gh), which was not found")
    dirty = _run(["git", "status", "--porcelain"], pr.root)
    if dirty.returncode != 0:
        raise SystemExit("--publish: this folder is not a git repository")
    if dirty.stdout.strip():
        raise SystemExit("--publish: commit your changes first (the release would not match what is committed):\n" + dirty.stdout)
    view = _run(["gh", "repo", "view", "--json", "visibility,nameWithOwner"], pr.root)
    if view.returncode != 0:
        raise SystemExit(f"--publish: gh could not find this repository on GitHub:\n{view.stderr.strip()}")
    info = json.loads(view.stdout)
    if info["visibility"] != "PRIVATE" and not public_ok:
        raise SystemExit(f"--publish: {info['nameWithOwner']} is {info['visibility']}. A release there shows the model's print files "
                         "to everyone. If that is what you want, add --public-ok.")
    r = _run(["gh", "release", "create", tag, str(zip_path), "--title", f"{zip_path.stem}", "--notes-file", str(notes_path)], pr.root)
    if r.returncode != 0:
        raise SystemExit(f"gh release create failed:\n{r.stderr.strip()}")
    log(f"  released on {info['nameWithOwner']} ({info['visibility'].lower()}): {r.stdout.strip()}")


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("--tag", default=datetime.date.today().isoformat(), help="version name (default: today's date)")
    ap.add_argument("--notes", default="", help="a line or two about this version")
    ap.add_argument("--force", action="store_true", help="bundle even though checks fail (the problems go in the README)")
    ap.add_argument("--publish", action="store_true", help="make a GitHub release with the zip (outward-facing: only when asked)")
    ap.add_argument("--public-ok", action="store_true", help="with --publish: the repository is public and that is intended")
    a = ap.parse_args()
    pr = Project(a.project)
    try:
        dst, notes = bundle(pr, a.tag, a.notes, a.force)
        if a.publish:
            publish(pr, a.tag, dst, notes, a.public_ok)
    except Exception as e:
        print(f"RELEASE FAILED\n{e}", file=sys.stderr)
        return 1
    if not a.publish:
        print("not published (that needs --publish)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
