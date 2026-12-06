---
name: showcase
description: Make a short animation of the model to show people - a turntable, a joint moving through its travel, or the model coming apart and going back together - as frames and a GIF. Use when the user wants a GIF, an animation, a turntable, a spin, something to post or put in a README, or to show how the model moves.
---

# Showcase animation

```
python -m studio.showcase                          # turntable: the model turns once
python -m studio.showcase --joint lid_open         # camera still, the joint goes end to end and back
python -m studio.showcase --joint lid_open --turn  # both
python -m studio.showcase --explode                # pulls apart along the explode vectors and returns
python -m studio.showcase --frames 48 --size 800x600 --seconds 4 --elevation 60
```

Output: `out/showcase/frames/frame-NNN.png` and, when the Pillow package is installed,
`out/showcase/<name>.gif`. One fixed camera frames the whole motion, so nothing jumps.

- Without Pillow it says so and leaves the frames. Offer `pip install pillow` (optional; nothing else needs
  it), or use the frames in any video tool.
- Colours are the parts' manifest colours (or their filament's). Parts are drawn solid: no see-through.
- `--elevation`: 90 looks from the side, 0 from straight above; 60 is the usual three-quarter view.
- File size: frames x size. 36 frames at 720x540 is a few hundred kB for a simple model; halve the frames
  or the size for something to paste into a chat.

Look at a few frames yourself (first, middle, last) before handing it over: check the moving part really
moves the right way and nothing passes through anything (`python -m studio.check` first).

For software-driven models this shows the joint's travel, not the behaviour the code produces: for that,
record the viewer. For still pictures: `python -m studio.render` (`view` skill). The output is generated and
git-ignored: to use a GIF in the README, copy it into `docs/img/` and ask before committing a large file.
