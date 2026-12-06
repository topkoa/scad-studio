"""Write a systemd service file that starts the model's control code when the device boots.

    python -m studio.sim.service [--user pi] [--mode idle] [--name my-model]

Run it on the device, in the project folder. It writes out/<name>.service, filled in with this folder and this
Python, and prints the commands that install it. It installs nothing itself: those commands need sudo and
are yours to run.

The service runs  python -m studio.sim.run --hw  in the project folder, restarts it if it stops, and waits
5 seconds between tries so a wiring fault does not spin.
"""
import getpass
import re
import sys

from ..project import Project, args

UNIT = """[Unit]
Description={name}: control code (scad-studio)
After=multi-user.target

[Service]
Type=simple
User={user}
WorkingDirectory={root}
ExecStart={python} -m studio.sim.run --hw{mode}
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
"""


def main():
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("--user", default=getpass.getuser(), help="the user the service runs as (default: you)")
    ap.add_argument("--mode", help="mode to start in")
    ap.add_argument("--name", help="service name (default: the model's name)")
    a = ap.parse_args()
    pr = Project(a.project)
    m = pr.manifest()
    if not m.get("control"):
        print('model/studio.json has no "control" section: there is nothing to start', file=sys.stderr)
        return 1
    name = re.sub(r"[^a-z0-9-]+", "-", (a.name or m.get("name", "model")).lower()).strip("-") or "model"
    pr.out.mkdir(exist_ok=True)
    dst = pr.out / f"{name}.service"
    dst.write_text(UNIT.format(name=name, user=a.user, root=pr.root.as_posix(), python=sys.executable.replace("\\", "/"),
                               mode=f" --mode {a.mode}" if a.mode else ""), encoding="utf-8", newline="\n")
    print(f"wrote out/{name}.service. Read it, then on the device:\n")
    print(f"    sudo cp out/{name}.service /etc/systemd/system/\n    sudo systemctl daemon-reload\n    sudo systemctl enable --now {name}\n")
    print(f"    systemctl status {name}          # is it running\n    journalctl -u {name} -f          # what it prints\n"
          f"    sudo systemctl disable --now {name}     # stop starting at boot")
    if sys.platform == "win32":
        print("\nnote: this was run on Windows, so the paths in the file are this PC's. Run it again on the device.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
