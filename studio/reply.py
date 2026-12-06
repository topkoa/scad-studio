"""Answer the user's marks on the model itself: a reply pinned to the spot, which they can accept or answer back.

    python -m studio.reply 1 "Lid is 3 mm thick now (lid_t)"          # pin 1 of the newest set of marks
    python -m studio.reply M2 "That gap is 0.4 mm by design" --status no      # a measurement; not changed, and why
    python -m studio.reply 3 "Which face: the top or the rim?" --status question
    python -m studio.reply 20260101-120000/1 "Thicker again: 4 mm"    # a thread, by its id (one the user answered)
    python -m studio.reply --at lid 10 -20 30 "Moved the hinge 2 mm to keep its clearance"    # a note of your own
    python -m studio.reply --list

The viewer shows each reply as a pin on the part (green: done, amber: a question, grey: not changed, blue: a
note) and in a list, with the user's note above it. There the user presses OK (the thread closes) or types an
answer (the thread opens again, and the hook that delivers marks hands it to Claude with their next message).

Threads live in out/feedback/threads.json. Standard library only: the hook reads them too.
"""
import json
import os
import sys
import time
from pathlib import Path

STATUSES = ("done", "question", "no", "note")        # what Claude may set; "open" and "closed" are the user's
MAX_THREADS = 300
MAX_TEXT = 1500


def _now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def read(feedback):
    f = Path(feedback) / "threads.json"
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def write(feedback, threads):
    feedback = Path(feedback)
    feedback.mkdir(parents=True, exist_ok=True)
    if len(threads) > MAX_THREADS:                       # the oldest closed ones go first
        closed = [t for t in threads if t.get("status") == "closed"]
        drop = {id(t) for t in closed[:len(threads) - MAX_THREADS]}
        threads = [t for t in threads if id(t) not in drop][-MAX_THREADS:]
    tmp = feedback / f"threads.{os.getpid()}.tmp"
    tmp.write_text(json.dumps(threads, indent=1), encoding="utf-8")
    tmp.replace(feedback / "threads.json")


def marks_file(feedback, name=None):
    """A set of marks by name ("marks-20260101-120000", with or without "marks-"), or the newest; handled or not."""
    feedback = Path(feedback)
    files = sorted([*feedback.glob("marks-*.json"), *(feedback / "done").glob("marks-*.json")], key=lambda f: f.name)
    if name:
        stem = Path(name).stem
        stem = stem if stem.startswith("marks-") else "marks-" + stem
        files = [f for f in files if f.stem == stem]
    if not files:
        raise ValueError(f"no marks {name or 'yet'} in out/feedback/")
    return files[-1]


def _spot(data, n):
    """Where a pin or measurement of a set of marks is, and what the user wrote on it."""
    if str(n).upper().startswith("M"):
        q = next((q for q in data.get("measurements", []) if str(q.get("n")) == str(n)[1:]), None)
        if not q:
            raise ValueError(f"no measurement {n} in that set")
        a = q.get("from", {})
        note = f"measured {q.get('distance_mm')} mm" + (f": {q['note']}" if q.get("note") else "")
        return {"kind": "measure", "part": a.get("part"), "model_mm": a.get("model_mm"), "note": note}
    p = next((p for p in data.get("pins", []) if str(p.get("n")) == str(n)), None)
    if not p:
        raise ValueError(f"no pin {n} in that set (it has {', '.join(str(p.get('n')) for p in data.get('pins', [])) or 'none'})")
    if p.get("kind") == "area":
        c = p.get("centre") or {}
        if not c.get("part") and p.get("parts"):
            q = p["parts"][0]
            c = {"part": q.get("name"), "model_mm": [round((lo + hi) / 2, 1) for lo, hi in zip(q["model_min_mm"], q["model_max_mm"])]}
        return {"kind": "area", "part": c.get("part"), "model_mm": c.get("model_mm"), "note": p.get("note", "")}
    return {"kind": "point", "part": p.get("part"), "model_mm": p.get("model_mm"), "normal": p.get("normal"), "note": p.get("note", "")}


def _say(thread, who, text, status):
    thread["messages"].append({"from": who, "text": text[:MAX_TEXT], "at": _now()})
    thread["status"], thread["updated"] = status, _now()


def reply(feedback, target, text, status="done", marks=None):
    """Claude's answer to pin `target` ("1", "M2") of a set of marks, or to a thread by id ("<stamp>/<n>")."""
    if status not in STATUSES:
        raise ValueError(f"status must be one of {', '.join(STATUSES)}")
    if not text.strip():
        raise ValueError("a reply needs some text")
    threads = read(feedback)
    target = str(target)
    t = next((t for t in threads if t["id"] == target), None)
    if not t and "/" not in target:
        f = marks_file(feedback, marks)
        tid = f"{f.stem[len('marks-'):]}/{target.upper() if target.upper().startswith('M') else target}"
        t = next((t for t in threads if t["id"] == tid), None)
        if not t:
            spot = _spot(json.loads(f.read_text(encoding="utf-8")), target)
            t = {"id": tid, "set": f.stem, "n": tid.split("/")[1], **{k: v for k, v in spot.items() if k != "note"}, "messages": []}
            if spot["note"].strip():
                t["messages"].append({"from": "user", "text": spot["note"][:MAX_TEXT], "at": _now()})
            threads.append(t)
    if not t:
        raise ValueError(f"no thread {target}. Threads: {', '.join(t['id'] for t in threads) or 'none'}")
    _say(t, "claude", text, status)
    write(feedback, threads)
    return t


def note(feedback, part, at, text):
    """A pin of Claude's own, not an answer to a mark."""
    if not text.strip():
        raise ValueError("a note needs some text")
    threads = read(feedback)
    stamp, k = time.strftime("%Y%m%d-%H%M%S"), 1
    while any(t["id"] == f"{stamp}/N{k}" for t in threads):
        k += 1
    t = {"id": f"{stamp}/N{k}", "n": f"N{k}", "kind": "note", "part": part, "model_mm": [float(x) for x in at], "messages": []}
    _say(t, "claude", text, "note")
    threads.append(t)
    write(feedback, threads)
    return t


def answer(feedback, tid, action, text=""):
    """From the viewer: the user closes a thread ("close") or answers it ("reopen", with text)."""
    threads = read(feedback)
    t = next((t for t in threads if t["id"] == tid), None)
    if not t:
        raise ValueError("no such thread")
    if action == "close":
        t["status"], t["updated"] = "closed", _now()
    elif action == "reopen":
        if not isinstance(text, str) or not text.strip():
            raise ValueError("say what is still wrong")
        _say(t, "user", text.strip(), "open")
    else:
        raise ValueError("action must be close or reopen")
    write(feedback, threads)
    return t


def waiting(feedback):
    """Threads the user answered that Claude has not answered since."""
    return [t for t in read(feedback) if t.get("status") == "open" and t.get("messages") and t["messages"][-1].get("from") == "user"]


def line(t):
    where = f"{t.get('part') or '?'} at {t.get('model_mm')} mm"
    said = [m for m in t.get("messages", []) if m.get("from") == "claude"]
    last = t["messages"][-1] if t.get("messages") else {}
    return (f'{t["id"]} ({where})' + (f': you wrote "{said[-1]["text"]}"' if said and last.get("from") == "user" else "")
            + (f' - {"user" if last.get("from") == "user" else "you"}: "{last.get("text", "")}"' if last else ""))


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--project", default=".", help="project folder (default: here)")
    ap.add_argument("target", nargs="?", help='pin number ("1"), measurement ("M2") or thread id ("20260101-120000/1")')
    ap.add_argument("text", nargs="?", help="the reply")
    ap.add_argument("--status", choices=STATUSES[:3], default="done", help="done (changed as asked), question (need an answer), no (not changed, and why)")
    ap.add_argument("--set", dest="marks", help="which set of marks the pin number is in (default: the newest)")
    ap.add_argument("--at", nargs=4, metavar=("PART", "X", "Y", "Z"), help="a note of your own at a spot on a part (model coordinates)")
    ap.add_argument("--list", action="store_true", help="list the threads that are not closed")
    a = ap.parse_args(argv)
    fb = Path(a.project).resolve() / "out" / "feedback"
    try:
        if a.list:
            rows = [t for t in read(fb) if t.get("status") != "closed"]
            print("\n".join(f'[{t["status"]}] {line(t)}' for t in rows) or "no threads")
            return 0
        if a.at:
            text = a.text if a.text is not None else a.target
            t = note(fb, a.at[0], a.at[1:], text or "")
        else:
            if a.target is None or a.text is None:
                ap.error("give a pin number (or thread id) and the reply, or --at PART X Y Z and a note")
            t = reply(fb, a.target, a.text, a.status, a.marks)
    except ValueError as e:
        print(f"studio.reply: {e}", file=sys.stderr)
        return 1
    print(f'[{t["status"]}] {t["id"]}: pinned on {t.get("part") or "no part"} at {t.get("model_mm")}')
    return 0


if __name__ == "__main__":
    sys.exit(main())
