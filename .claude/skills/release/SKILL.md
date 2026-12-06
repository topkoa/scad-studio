---
name: release
description: Bundle everything someone needs to print and build the model into one zip - print files, filament plan, parts sheet, shopping list, assembly guide, wiring table - and, only when the user explicitly asks, publish it as a GitHub release. Use when the user wants to hand the model to someone, share the print files, make a release or a version, or archive a finished state.
---

# Release bundle

```
python -m studio.release                              # out/release/<name>-<date>.zip
python -m studio.release --tag v2 --notes "Stronger hinge"
```

It runs the design checks and print prep first and refuses to bundle a model with problems (`--force`
bundles anyway and lists the problems in the zip's README). The zip holds `print/` (STLs, filament plan,
print settings), `sheet/` (parts sheet, shopping list), `assembly/` when the model has steps, `wiring/` when
it has cables, and a README saying what is what.

Before bundling: `python -m studio.check` passes, the steps read well (`assembly-guide` skill), hardware is
listed (`parts-sheet` skill), and if any mesh came from elsewhere, its licence allows sharing
(`model/mesh/SOURCES.md`, `import-mesh` skill). Open the zip's README and the parts sheet yourself once.

## Publishing: only when asked, and say what it does first

```
python -m studio.release --tag v2 --publish
```

This makes a GitHub release of the project's repository with the zip attached. It is outward-facing and
cannot be fully undone. So:

- Do it only when the user has asked for a release to be published, in this conversation, for this version.
  An earlier "yes" does not carry over to a later version.
- Before running it, tell the user which repository it goes to and whether that repository is private or
  public (`gh repo view --json visibility,nameWithOwner`).
- The tool refuses when there are uncommitted changes (commit first: ask), and refuses a **public**
  repository unless `--public-ok` is given. Add `--public-ok` only when the user has said, knowing it is
  public, that everyone may have the print files. A model made from this template is usually private.
- Never publish a bundle containing a mesh whose licence forbids sharing.
- If `gh` is missing or not signed in, say so and stop: the zip in `out/release/` can be shared by hand.

After publishing, give the user the release address the tool printed, and add a line to `docs/STATUS.md`.
