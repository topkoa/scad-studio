---
name: print-progress
description: Keep track of which parts have been printed and tell which need printing again after the design changed. Use when the user says they printed something, asks what is left to print, asks whether a change means reprinting a part, or comes back to a model partway through printing it.
---

# What is printed, what needs printing again

```
python -m studio.printed                          # status
python -m studio.printed mark lid base            # these are printed, as the model is now
python -m studio.printed mark --all --note "first set, grey PETG"
python -m studio.printed mark bracket --qty 2     # two of the four so far
python -m studio.printed unmark lid
```

The record is `model/printed.json`: commit it with the model. For each printed object it keeps the date and
the shape that was printed (volume, size and surface of each part of it).

Status compares that with the model now:

```
base: CHANGED since it was printed on 2026-03-02: base: z +0.20 mm
lid: printed 2026-03-02 (first set)
pin: not printed yet
to print: base pin    (python -m studio.print_prep base pin)
```

## When to use it

- The user says a part is printed: `mark` it then, before the next design change, or the record will be of
  the wrong shape. If the model has already moved on, say so instead of marking.
- Before proposing a change to a part that is already printed, say that it will mean a reprint, and offer a
  way that avoids it if there is one (change the mating part instead).
- After changes: run status and tell the user exactly which parts to print again and why, in their terms
  ("the base got 0.2 mm taller").

## Judging "changed"

It reports what moved; whether the old print still works is a judgement:

- A change away from every mating face (an engraving, a fillet) usually does not need a reprint. Say so, and
  `mark` it again so it stops being listed. Tell the user you did.
- A change to a fit, a hole position or a clearance does.
- A part printed with another (an inlay) belongs to its main part: marking either marks the object.
- A changed filament is reported too.

It compares shapes, not files, so re-exporting or reordering code never causes a false alarm; a change smaller
than about 0.02 mm in size is not seen.
