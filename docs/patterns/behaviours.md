# Behaviours: modes, idle motion, sequences

**Use for** deciding what a software-driven model does over time. Working example:
`examples/waver/control/`.

## Shape

- A **mode** is a named behaviour (`idle`, `wave`, `track`). Modes are listed in the manifest
  (`"control": {"modes": [...]}`); the viewer shows a button per mode. `manual` always exists and pauses the
  code.
- One class per mode in `control/behaviors/<mode>.py` with `enter(io)` and `tick(dt, io)`.
- `control/main.py` calls the current mode's `tick` every rig tick and `enter` when the mode changes.

## The one rule: never wait

`tick` is called 50 times a second and must return at once. No `sleep`, no loops waiting for something.
Keep a clock on `self` and act on it:

```python
class Blink:
    def enter(self, io):
        self.t = 0.0
    def tick(self, dt, io):
        self.t += dt
        io.led("light", "#ff0000" if self.t % 1.0 < 0.5 else None)
        if self.t > 5:
            io.set_mode("idle")
```

## Timed sequence

```python
STEPS = [(0.0, 90), (0.6, 150), (1.2, 30), (1.8, 90)]        # (start time, servo target)

class Nod:
    def enter(self, io):
        self.t = 0.0
    def tick(self, dt, io):
        self.t += dt
        target = [v for t0, v in STEPS if self.t >= t0][-1]
        io.write("neck_servo", target)
        if self.t > STEPS[-1][0] + 0.5:
            io.set_mode("idle")
```

The rig's speed limit turns the steps into smooth moves. To wait for a move to *finish* rather than for a
time, compare `io.actuator("neck_servo")` with the target.

## Idle that looks alive

Slow sines with unrelated periods, small amplitudes, an occasional random glance:

```python
io.write("pan_servo", 90 + 8 * math.sin(self.t * 0.31) + 5 * math.sin(self.t * 0.83))
if self.t > self.next_glance:
    self.glance = random.uniform(-25, 25); self.next_glance = self.t + random.uniform(3, 8)
```

## State inside a mode

When one mode has phases (reach, grip, lift), keep `self.phase` and a small `if / elif` chain, moving on when
its condition is met. If the phases start to deserve their own inputs and exits, make them modes.

## Getting it right

- **Entering a mode** should not assume where the actuators are: read `io.actuator(...)` or just write the
  targets and let the speed limit get there.
- **Every mode needs a way out** (a timeout, an input, a finished move).
- **Test without a browser**: `python -m studio.sim.run --seconds 6 --mode nod` prints the state each second
  and fails with a traceback if the code raises.
- **Randomness**: seed it in `setup` if you want repeatable runs while debugging.
