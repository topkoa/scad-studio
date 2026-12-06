---
name: update-template
description: Bring this project's tooling (studio tools, viewer, skills, pattern cards, CLAUDE.md) up to date with the scad-studio template it was made from, without touching the model. Use when the user asks to update, upgrade or sync the template or tools, wants a skill or feature the template gained after this project was created, or a tool mentioned in the docs is missing here.
---

# Update the tooling from the template

A project made from the template is a copy: it does not follow the template by itself. `studio.update` copies
the template's newer files in. It never touches `model/` (except the libraries `model/art.scad`, `model/fasteners.scad` and `model/electrics.scad`), `control/`,
`docs/SPEC.md`, `docs/STATUS.md`, `README.md` or anything in `out/`.

## Steps

1. **Commit first** (or check `git status` is clean), so the update is one change that can be read and undone.
   Ask before committing work the user hasn't seen.
2. Show what would change. Nothing is written:
   ```
   python -m studio.update
   ```
   The template is cloned from its public address (network needed). A fork or a local copy:
   `--from <git url or folder>`. To make that permanent, put `{"repo": "<url>"}` in `studio/template.json`.
3. Read the list to the user in a few lines: what is new, what is updated, what needs a look.
4. Apply:
   ```
   python -m studio.update --apply
   ```
5. **Files under "NEEDS A LOOK"** were edited in this project *and* differ in the template. They are left as
   they are; the template's version of each is in `out/template-update/<same path>`. Merge by hand: read both,
   keep the project's own additions, take the template's changes. `CLAUDE.md` is the usual one (projects add
   their own notes to it). Don't overwrite a file the user changed without saying what would be lost.
6. Prove nothing broke:
   ```
   python -m studio.doctor
   python -m studio.check
   ```
   `pip install -r requirements.txt` again if `requirements.txt` changed. Restart the viewer server if it was
   running (it loaded the old tools). New permissions or hooks in `.claude/settings.json` apply from the next
   Claude Code session.
7. Tell the user what they gained (new skills, new tools), then commit the update as its own commit.
   Add a dated line to `docs/STATUS.md`.

## How it decides

No record is kept of which template version a project started from. For each template-owned file: if the
copy here is identical to *any* version that file ever had in the template, it was never edited here and is
replaced. If it matches none, it was edited here: conflict, left alone. Files that exist only here (a skill
of the project's own) are left alone. Files the template deleted are deleted here only if unedited.

## Limits

- A project that changed a tool and wants to keep the change will see that file as "needs a look" on every
  update until merged. For a change that would help everyone, suggest sending it to the template instead.
- If this copy's `studio/update.py` is missing (a project older than the tool), fetch that one file from the
  template into `studio/` and run it: it brings the rest.
- The model itself is never migrated. If an update changes what the manifest accepts, `studio.doctor` says
  what to fix, and `docs/MANIFEST.md` is the reference.
