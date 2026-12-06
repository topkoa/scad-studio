"""The rig: runs a project's control code at a fixed rate, the same way in the viewer and on real hardware.

    control code  --io.write-->  targets  --range + speed limits-->  values  --driver.write-->  servo / virtual
                                                                        |
                                                   actuator map + kinematics --> joint values --> viewer

The viewer shows what the limited actuator values produce, not what the code asked for: a command outside an
actuator's range, or faster than it can move, looks in the viewer like it would on the bench.

A driver is any object with write(actuator_id, value), led(indicator_id, (r, g, b)) and close(). VirtualDriver
only remembers; a project's control/drivers_hw.py talks to the real thing. A driver may also have poll(rig),
called at the start of every tick, to feed real buttons and sensors in with rig.set_input(id, value).

Project code (the manifest's control.module, e.g. control/main.py) defines:

    class Controller:
        def setup(self, io): ...            # once, and again after the code is reloaded
        def tick(self, dt, io): ...         # every 1/hz seconds, except in "manual" mode

and may define control/kinematics.py with joints(actuators, joints) -> dict for linkages that a straight-line
map can't describe. See docs/patterns/.
"""
import importlib
import sys
import threading
import time
import traceback
from collections import deque


def interp(table, x):
    """Piecewise-linear lookup in [[x0, y0], [x1, y1], ...] (x ascending); held flat beyond the ends."""
    if x <= table[0][0]:
        return table[0][1]
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return table[-1][1]


def rgb(c):
    """"#rrggbb", (r, g, b) 0-255, or None/False for off -> [r, g, b]."""
    if not c:
        return [0, 0, 0]
    if isinstance(c, str):
        c = c.lstrip("#")
        return [int(c[i:i + 2], 16) for i in (0, 2, 4)]
    return [max(0, min(255, int(v))) for v in c][:3]


class VirtualDriver:
    def __init__(self):
        self.values, self.leds = {}, {}

    def write(self, actuator, value):
        self.values[actuator] = value

    def led(self, indicator, colour):
        self.leds[indicator] = colour

    def close(self):
        pass


class IO:
    """What control code sees. The same object in the simulator and on hardware."""

    def __init__(self, rig):
        self._rig = rig
        self.time = 0.0          # seconds since the rig started

    @property
    def mode(self):
        return self._rig.mode

    def set_mode(self, mode):
        """Switch mode from the code itself (e.g. a button press starts "wave", which later returns to "idle")."""
        self._rig.set_mode(mode)

    def read(self, input_id):
        """Current value of an input: 0/1 for a button or toggle, a number for a range."""
        return self._rig.inputs[input_id]

    def pressed(self, input_id):
        """True for one tick each time a button goes down."""
        return input_id in self._rig._edges

    def write(self, actuator_id, value):
        """Ask an actuator to go to value. It gets there at its own speed and never leaves its range."""
        self._rig.targets[actuator_id]            # KeyError here names an actuator missing from the manifest
        self._rig.targets[actuator_id] = float(value)

    def actuator(self, actuator_id):
        """Where the actuator is now (its limited value), which lags behind what was written."""
        return self._rig.values[actuator_id]

    def led(self, indicator_id, colour):
        """Set an indicator: "#rrggbb", (r, g, b), or None for off."""
        self._rig.indicators[indicator_id]
        self._rig.indicators[indicator_id] = rgb(colour)

    def log(self, *words):
        self._rig.log.append(f"{self.time:7.2f}  " + " ".join(str(w) for w in words))


class Rig:
    def __init__(self, manifest, root, driver=None):
        self.root = str(root)
        self.driver = driver or VirtualDriver()
        self.lock = threading.RLock()
        self.log = deque(maxlen=60)
        self.error = None
        self.controller = None
        self._edges, self._pending_edges = set(), set()
        self._stop = threading.Event()
        self.io = IO(self)
        self.configure(manifest, first=True)

    # ---------- setup ----------
    def configure(self, manifest, first=False):
        """Take the manifest (again, after a model change), keeping values for the things that still exist."""
        with self.lock:
            self.m = manifest
            c = manifest.get("control") or {}
            self.hz = float(c.get("hz", 50))
            self.modes = list(c.get("modes") or ["run"])
            if "manual" not in self.modes:
                self.modes.append("manual")
            self.actuators = {a["id"]: a for a in manifest.get("actuators", [])}
            old_t, old_v = getattr(self, "targets", {}), getattr(self, "values", {})
            rest = {k: a.get("rest", min(max(0, a["range"][0]), a["range"][1])) for k, a in self.actuators.items()}
            self.targets = {k: old_t.get(k, rest[k]) for k in self.actuators}
            self.values = {k: old_v.get(k, rest[k]) for k in self.actuators}
            old_in = getattr(self, "inputs", {})
            self.inputs = {i["id"]: old_in.get(i["id"], i.get("value", i.get("min", 0))) for i in manifest.get("inputs", [])}
            old_led = getattr(self, "indicators", {})
            self.indicators = {i["id"]: old_led.get(i["id"], [0, 0, 0]) for i in manifest.get("indicators", [])}
            if first or self.mode not in self.modes:
                self.mode = self.modes[0]
        self.load_code()

    def load_code(self):
        """(Re)import the project's control package and make a fresh Controller."""
        c = self.m.get("control") or {}
        name = c.get("module")
        with self.lock:
            self.controller, self.kinematics, self.error = None, None, None
            if not name:
                return
            if self.root not in sys.path:
                sys.path.insert(0, self.root)
            top = name.split(".")[0]
            for k in [k for k in sys.modules if k == top or k.startswith(top + ".")]:
                del sys.modules[k]
            importlib.invalidate_caches()
            try:
                self.controller = importlib.import_module(name).Controller()
                try:
                    self.kinematics = importlib.import_module(top + ".kinematics").joints
                except ModuleNotFoundError as e:
                    if e.name != top + ".kinematics":
                        raise
                if hasattr(self.controller, "setup"):
                    self.controller.setup(self.io)
                self.log.append(f"{self.io.time:7.2f}  control code loaded ({name})")
            except Exception:
                self._fail("loading control code")

    def _fail(self, doing):
        self.controller = None
        self.error = f"Error {doing}:\n{traceback.format_exc(limit=-4)}"
        self.log.append(self.error.strip().splitlines()[-1])

    # ---------- from outside (viewer / tests) ----------
    def set_mode(self, mode):
        if mode not in self.modes:
            raise ValueError(f"unknown mode {mode!r}: one of {self.modes}")
        with self.lock:
            self.mode = mode

    def set_input(self, input_id, value):
        with self.lock:
            if input_id not in self.inputs:
                raise ValueError(f"unknown input {input_id!r}")
            value = float(value)
            if value and not self.inputs[input_id]:
                self._pending_edges.add(input_id)
            self.inputs[input_id] = value

    def set_target(self, actuator_id, value):
        """Manual mode: the viewer's actuator sliders."""
        with self.lock:
            if actuator_id not in self.targets:
                raise ValueError(f"unknown actuator {actuator_id!r}")
            self.targets[actuator_id] = float(value)

    # ---------- the loop ----------
    def tick(self, dt):
        with self.lock:
            self.io.time += dt
            if hasattr(self.driver, "poll"):          # a hardware driver reads its buttons and sensors here
                self.driver.poll(self)
            self._edges, self._pending_edges = self._pending_edges, set()
            if self.controller and self.mode != "manual":
                try:
                    self.controller.tick(dt, self.io)
                except Exception:
                    self._fail("in Controller.tick")
            for k, a in self.actuators.items():
                lo, hi = a["range"]
                goal = min(max(self.targets[k], lo), hi)
                step = a.get("speed", 0) * dt
                v = self.values[k]
                self.values[k] = goal if not step or abs(goal - v) <= step else v + (step if goal > v else -step)
                self.driver.write(k, self.values[k])
            for k, c in self.indicators.items():
                self.driver.led(k, c)

    def joints(self):
        """Joint values the current actuator values produce."""
        m = self.m
        j = {k: d.get("rest", d["min"]) for k, d in m.get("joints", {}).items()}
        for k, a in self.actuators.items():
            if "drives" in a:
                table = (a.get("map") or {}).get("linear") if isinstance(a.get("map"), dict) else None
                j[a["drives"]] = interp(table, self.values[k]) if table else self.values[k]
        if self.kinematics:
            j.update(self.kinematics(dict(self.values), dict(j)) or {})
        for c in m.get("coupled", []):
            j[c["joint"]] = j[c["from"]] * c.get("ratio", 1) + c.get("offset", 0)
        return j

    def state(self):
        with self.lock:
            error = self.error
            try:
                joints = self.joints()
            except Exception:
                joints, error = {}, error or f"Error in kinematics:\n{traceback.format_exc(limit=-3)}"
            return {
                "time": round(self.io.time, 3), "mode": self.mode, "modes": self.modes,
                "joints": {k: round(v, 3) for k, v in joints.items()},
                "actuators": {k: {"value": round(self.values[k], 3), "target": round(self.targets[k], 3),
                                  "clamped": not a["range"][0] <= self.targets[k] <= a["range"][1]}
                              for k, a in self.actuators.items()},
                "inputs": dict(self.inputs), "indicators": dict(self.indicators),
                "log": list(self.log)[-12:], "error": error,
            }

    def run(self):
        """Blocks: tick at hz until stop()."""
        dt = 1 / self.hz
        nxt = time.perf_counter()
        while not self._stop.is_set():
            self.tick(dt)
            nxt += dt
            delay = nxt - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            else:
                nxt = time.perf_counter()          # fell behind (a slow tick): don't try to catch up

    def start(self):
        threading.Thread(target=self.run, daemon=True, name="rig").start()

    def stop(self):
        self._stop.set()
        self.driver.close()
