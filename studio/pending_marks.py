"""Marks the user sent from the viewer that have not been dealt with yet.

    python -m studio.pending_marks                 # list them (prints nothing when there are none)
    python -m studio.pending_marks --done all      # after acting on them: move to out/feedback/done/
    python -m studio.pending_marks --done out/feedback/marks-20260101-120000.json

Runs as a Claude Code hook on every user message (.claude/settings.json), so Claude is told about new marks
without the user having to mention them. It also lists the replies (studio.reply) the user answered back in the
viewer. It must never fail or be slow: standard library only, errors swallowed.
"""
import json
import sys
from pathlib import Path


def pending(root):
    fb = Path(root) / "out" / "feedback"
    return sorted(fb.glob("marks-*.json")) if fb.exists() else []


def summary(f, root):
    d = json.loads(f.read_text(encoding="utf-8"))
    rel = f.relative_to(root).as_posix()
    lines = [f"- {rel} (sent {d.get('received', '?')}" + (f", picture {d['picture']}" if d.get("picture") else "") + ")"]
    for p in d.get("pins", []):
        note = (p.get("note") or "").strip() or "(no note)"
        if p.get("kind") == "area":
            where = "area over " + ", ".join(q.get("name", "?") for q in p.get("parts", []))
        else:
            where = f"{p.get('part', '?')} at {p.get('model_mm')} mm"
            feature = p.get("feature") or {}
            if feature.get("text"):                    # what the pin is on, as the viewer recognised it (viewer/features.js)
                where += f", on: {str(feature['text'])[:200]}"
        lines.append(f'    {p.get("n")}. {where}: "{note}"')
    for q in d.get("measurements", []):
        a, b = q.get("from", {}), q.get("to", {})
        note = (q.get("note") or "").strip()
        on = lambda e: f" ({str(e['feature']['text'])[:120]})" if (e.get("feature") or {}).get("text") else ""
        line = (f"    M{q.get('n')}. measured {q.get('distance_mm')} mm from {a.get('part', '?')} at {a.get('model_mm')}{on(a)} "
                f"to {b.get('part', '?')} at {b.get('model_mm')}{on(b)}")
        if q.get("between_features"):                  # the size between the two features, wherever on them the clicks fell
            line += f"; {q['between_features']} {q.get('between_features_mm')} mm"
        t = q.get("target") or {}
        if t.get("want_mm") is not None:
            line += f"; SHOULD BE {t['want_mm']} mm {t.get('what', '')} (now {t.get('now_mm')})"
        lines.append(line + (f': "{note}"' if note else ""))
    return lines


def main(argv):
    root = Path.cwd()
    if "--project" in argv:
        i = argv.index("--project")
        root = Path(argv[i + 1]).resolve()
        argv = argv[:i] + argv[i + 2:]
    if "--done" in argv:
        which = argv[argv.index("--done") + 1:] or ["all"]
        files = pending(root) if which == ["all"] else [(root / w).resolve() for w in which if not w.startswith("--")]
        done = root / "out" / "feedback" / "done"
        done.mkdir(parents=True, exist_ok=True)
        for f in files:
            for g in (f, f.with_suffix(".png")):
                if g.exists():
                    g.replace(done / g.name)
        print(f"archived {len(files)} mark file(s) to out/feedback/done/")
        return 0
    files = pending(root)
    try:
        from .reply import line, waiting
        answered = waiting(root / "out" / "feedback")
    except Exception:
        answered = []
    if answered:
        print(f"[scad-studio] The user answered {len(answered)} of your replies pinned on the model: what you did there is "
              "not right yet, or they answered your question. Handle each, then answer it again with "
              '`python -m studio.reply <id> "..."` (`marks` skill):')
        for t in answered[:12]:
            print("- " + line(t))
    try:
        from .dimensions import changed
        moved = changed(root, tell=True)
    except Exception:
        moved = []
    if moved:
        print("[scad-studio] The user changed dimensions with the viewer's sliders (the model file is already changed; "
              "this is said once): " + "; ".join(f"{r['id']} {r['from']:g} -> {r['to']:g}" for r in moved[:30])
              + ". Take these as theirs: do not put them back. Run `python -m studio.check` before building on them.")
    if not files:
        return 0
    print(f"[scad-studio] The user sent {len(files)} set(s) of marks from the 3D viewer that have not been handled yet. "
          "Unless their message is about something else entirely, handle them now with the `marks` skill "
          "(read the JSON and the picture; coordinates are OpenSCAD model coordinates in mm):")
    for f in files[:8]:
        print("\n".join(summary(f, root)))
    if len(files) > 8:
        print(f"- and {len(files) - 8} more in out/feedback/")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")      # notes and sizes are not always in the console's code page
    except Exception:
        pass
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception:
        sys.exit(0)
