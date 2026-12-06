"""Run a project's control code without the viewer: on the real hardware, or as a quick text check.

    python -m studio.sim.run --hw                 # on the device: uses control/drivers_hw.py (class Driver)
    python -m studio.sim.run --seconds 5          # virtual: prints the state once a second, then stops
    python -m studio.sim.run --seconds 3 --press button --mode idle

Only the Python standard library is needed, so this runs on a Raspberry Pi as it is.
"""
import importlib
import json
import sys
import threading
import time

from ..project import Project, args
from .rig import Rig


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("--hw", action="store_true", help="drive real hardware through control/drivers_hw.py")
    ap.add_argument("--seconds", type=float, default=0, help="stop after this long (default: run until Ctrl+C)")
    ap.add_argument("--mode", help="start in this mode")
    ap.add_argument("--press", action="append", default=[], metavar="INPUT", help="press this button after 1 second")
    a = ap.parse_args()
    pr = Project(a.project)
    m = pr.manifest()                      # joint origins are not needed to run the code, so no export is needed
    if any(isinstance(j.get(k), str) for j in m.get("joints", {}).values() for k in ("min", "max", "rest")):
        m = pr.resolved()                  # ...unless a joint's limits come from the model
    if not m.get("control"):
        print('model/studio.json has no "control" section: nothing to run', file=sys.stderr)
        return 1
    driver = None
    if a.hw:
        sys.path.insert(0, str(pr.root))
        top = m["control"]["module"].split(".")[0]
        driver = importlib.import_module(top + ".drivers_hw").Driver(m)
    rig = Rig(m, pr.root, driver)
    if a.mode:
        rig.set_mode(a.mode)
    rig.start()
    for i, name in enumerate(a.press):
        threading.Timer(1 + i * 0.5, lambda n=name: (rig.set_input(n, 1), threading.Timer(0.2, rig.set_input, (n, 0)).start())).start()
    t0 = time.time()
    try:
        while not a.seconds or time.time() - t0 < a.seconds:
            time.sleep(1)
            s = rig.state()
            print(json.dumps({k: s[k] for k in ("time", "mode", "joints", "actuators", "indicators")}))
            if s["error"]:
                print(s["error"], file=sys.stderr)
                return 1
    except KeyboardInterrupt:
        pass
    finally:
        rig.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
