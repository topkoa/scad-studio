"""Waver's control software. The same file runs in the viewer's simulator and on the real device.

The rig calls Controller.tick(dt, io) 50 times a second (control.hz in model/studio.json). Everything the
code can sense or move goes through `io`:

    io.read("energy")          an input's value          io.pressed("wave")     True once per button press
    io.write("arm_servo", 90)  ask an actuator to move   io.actuator("arm_servo")  where it actually is
    io.led("light", "#00ff00") set an indicator          io.mode / io.set_mode("wave")
    io.time                    seconds since start       io.log("text")         shows in the viewer

One behaviour per mode, in behaviors/. This file only picks the one for the current mode.
"""
from .behaviors import idle, wave

BEHAVIORS = {"idle": idle.Idle, "wave": wave.Wave}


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
