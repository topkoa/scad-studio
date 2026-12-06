"""This project's control software. The same file runs in the viewer's simulator and on the real device.

The rig calls Controller.tick(dt, io) control.hz times a second (model/studio.json), except in "manual" mode,
where the viewer's sliders move the actuators. Everything the code can sense or move goes through `io`:

    io.read("id")              an input's value          io.pressed("id")       True once per button press
    io.write("id", value)      ask an actuator to move   io.actuator("id")      where it actually is now
    io.led("id", "#rrggbb")    set an indicator          io.mode / io.set_mode("name")
    io.time                    seconds since start       io.log("text")         shows in the viewer

Ids are the ones in the manifest's "actuators", "inputs" and "indicators". Keep hardware out of this file:
anything that touches pins or buses belongs in drivers_hw.py, so this code runs unchanged in the simulator.

One behaviour per mode, in behaviors/. Add a mode: write behaviors/<name>.py, list it in BEHAVIORS here and
in "control": {"modes": [...]} in the manifest.
"""
from .behaviors import idle

BEHAVIORS = {"idle": idle.Idle}


class Controller:
    def setup(self, io):
        self.behaviors = {name: cls() for name, cls in BEHAVIORS.items()}
        self.current = None

    def tick(self, dt, io):
        b = self.behaviors.get(io.mode)
        if b is not self.current:               # the mode changed (the viewer's buttons, or io.set_mode)
            self.current = b
            if b:
                io.log("mode:", io.mode)
                b.enter(io)
        if b:
            b.tick(dt, io)
