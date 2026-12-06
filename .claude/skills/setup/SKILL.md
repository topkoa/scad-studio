---
name: setup
description: Get this machine ready for the scad-studio workflow - find or install OpenSCAD, install Python packages, verify with the doctor. Use on a fresh clone, or when a studio tool says OpenSCAD is not found or a package is missing.
---

# Setup

1. Run `python -m studio.doctor`. If every row is `ok`, stop: nothing to do.
   - If `python` itself is not found, try `python3` or `py`. If only one of those works, tell the user, and
     change the hook command in `.claude/settings.json` to match (it calls `python -m studio.pending_marks`).
2. OpenSCAD row is FAIL (not found):
   - Ask before installing anything. Point the user to the **development snapshot** on
     https://openscad.org/downloads.html (Windows installer or zip, macOS dmg, Linux AppImage). A package
     manager may have it too (`winget search openscad`, `brew search openscad`, `openscad-nightly` on some
     Linux distributions): check what the search shows rather than guessing a package name.
   - If it is installed somewhere unusual, write `{"openscad": "<full path to the executable>"}` to
     `studio.local.json` in the repository root (git-ignored), or set the `OPENSCAD` environment variable.
3. OpenSCAD row is `warn` (an old release without the Manifold backend): everything works but exports are
   far slower. Recommend the development snapshot; carry on if the user prefers not to.
4. Packages row is `warn`: `pip install -r requirements.txt`. Only `studio.check` and `studio.print_prep`
   need them; the viewer and the simulator run on the standard library alone.
5. Run the doctor again and show the result.
6. Prove the whole chain once: `python -m studio.check` on the model that is there. It should end with
   `all checks pass`.
