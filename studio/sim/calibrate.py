"""Find an actuator's real limits on the bench: jog it by hand, note where the mechanism really stops.

    python -m studio.sim.calibrate arm_servo --hw            # on the device, through control/drivers_hw.py
    python -m studio.sim.calibrate arm_servo                 # dry run on a PC: prints what it would send
    python -m studio.sim.calibrate arm_servo --hw --beyond 15   # allow going this far outside the declared range

Type a command and press Enter (works over SSH):

    +  -        one step up / down          ++  --     five steps
    90          go straight to 90           step 0.5   change the step size (default 1)
    min  max    the actuator is at its safe low / high end: remember this value
    rest        this is where it should sit when idle
    show        what has been remembered    save       write it down and stop     quit   stop without saving

Nothing but this one actuator is driven, and the control code is not running. Moves are immediate, not
speed-limited: use small steps near the ends, and keep a hand on the power.

save writes out/calibration.json and prints the lines to put in the actuator's entry in model/studio.json
("range", "rest"). The manifest stays the one place the limits live: nothing is changed for you.
Only the Python standard library is needed.
"""
import importlib
import json
import sys

from ..project import Project, args


class _Echo:
    def write(self, actuator, value):
        print(f"    (dry run) {actuator} <- {value:g}")

    def close(self):
        pass


def session(actuator, driver, lines, beyond=0.0, out=print):
    """Run the jog commands in `lines` (an iterable of text). Returns the remembered values, or None if not saved."""
    lo, hi = actuator["range"]
    value = float(actuator.get("rest", (lo + hi) / 2))
    step, found = 1.0, {}
    out(f"{actuator['id']}: declared range {lo:g} to {hi:g}, starting at {value:g}. Commands: + - ++ -- <number> step N min max rest show save quit")
    driver.write(actuator["id"], value)
    for raw in lines:
        cmd = raw.strip().lower()
        if not cmd:
            continue
        target = None
        if cmd in ("+", "-", "++", "--"):
            target = value + step * (5 if len(cmd) == 2 else 1) * (1 if cmd[0] == "+" else -1)
        elif cmd in ("min", "max", "rest"):
            found[cmd] = value
            out(f"    {cmd} = {value:g}")
        elif cmd == "show":
            out(f"    at {value:g}, step {step:g}, remembered {found or 'nothing yet'}")
        elif cmd.startswith("step"):
            try:
                step = abs(float(cmd.split()[1]))
                out(f"    step {step:g}")
            except (IndexError, ValueError):
                out("    step needs a number: step 0.5")
        elif cmd == "save":
            if "min" in found and "max" in found and found["min"] > found["max"]:
                found["min"], found["max"] = found["max"], found["min"]
            return found
        elif cmd in ("quit", "q", "exit"):
            return None
        else:
            try:
                target = float(cmd)
            except ValueError:
                out(f"    not a command: {raw.strip()!r}")
        if target is not None:
            clamped = max(lo - beyond, min(hi + beyond, target))
            if clamped != target:
                out(f"    held at {clamped:g}: {target:g} is outside the declared range" + (f" plus {beyond:g}" if beyond else " (use --beyond N to go past it)"))
            value = clamped
            driver.write(actuator["id"], value)
            out(f"    {value:g}")
    return None


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("actuator", help="actuator id from model/studio.json")
    ap.add_argument("--hw", action="store_true", help="drive the real hardware through control/drivers_hw.py")
    ap.add_argument("--beyond", type=float, default=0, help="allow going this far outside the declared range")
    a = ap.parse_args()
    pr = Project(a.project)
    m = pr.manifest()
    acts = {x["id"]: x for x in m.get("actuators", [])}
    if a.actuator not in acts:
        print(f"no actuator {a.actuator!r}. Actuators: {', '.join(acts) or 'none'}", file=sys.stderr)
        return 1
    driver = _Echo()
    if a.hw:
        sys.path.insert(0, str(pr.root))
        top = m["control"]["module"].split(".")[0]
        driver = importlib.import_module(top + ".drivers_hw").Driver(m)
    try:
        found = session(acts[a.actuator], driver, sys.stdin, a.beyond)
    except KeyboardInterrupt:
        found = None
    finally:
        driver.close()
    if not found:
        print("nothing saved")
        return 0
    pr.out.mkdir(exist_ok=True)
    f = pr.out / "calibration.json"
    data = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    data[a.actuator] = found
    f.write_text(json.dumps(data, indent=1), encoding="utf-8")
    old = acts[a.actuator]
    print(f"saved to out/calibration.json. In model/studio.json, actuator {a.actuator!r}:")
    if "min" in found or "max" in found:
        print(f'    "range": [{found.get("min", old["range"][0]):g}, {found.get("max", old["range"][1]):g}]      (was {old["range"]})')
    if "rest" in found:
        print(f'    "rest": {found["rest"]:g}')
    print('If the actuator drives a joint through "map": {"linear": ...}, check the map still covers the new range,\n'
          "then run python -m studio.limits to see that the joint's range is clear.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
