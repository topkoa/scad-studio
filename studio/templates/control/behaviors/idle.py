"""Idle: what the thing does when nothing is asking anything of it.

A behaviour is a small class with enter(io), called when its mode starts, and tick(dt, io), called every
rig tick while its mode is on. Keep state on self; never sleep or block: return quickly and carry on next tick.
"""


class Idle:
    def enter(self, io):
        self.t = 0.0

    def tick(self, dt, io):
        self.t += dt
        # Example: hold every actuator where it is and do nothing else. Replace with real behaviour, e.g.
        #   io.write("arm_servo", 90 + 10 * math.sin(self.t))
        #   if io.pressed("button"): io.set_mode("other_mode")
