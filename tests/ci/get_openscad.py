"""Download the newest OpenSCAD development snapshot for this machine and print the path of its executable.

    python tests/ci/get_openscad.py DEST_DIR

For automated test runs (.github/workflows/tests.yml). Snapshots are replaced daily, so the file name is read
from the download listing instead of being written down here. On a machine of your own, install OpenSCAD the
usual way: python -m studio.doctor says where to get it.
"""
import os
import re
import shutil
import stat
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

LISTING = "https://files.openscad.org/snapshots/"
PATTERN = {"linux": r"OpenSCAD-(\d{4}\.\d{2}\.\d{2})-x86_64\.AppImage",
           "win32": r"OpenSCAD-(\d{4}\.\d{2}\.\d{2})-x86-64\.zip",
           "darwin": r"OpenSCAD-(\d{4}\.\d{2}\.\d{2})\.dmg"}


def fetch(url, dst=None):
    req = urllib.request.Request(url, headers={"User-Agent": "scad-studio-tests"})
    with urllib.request.urlopen(req, timeout=300) as r:
        if dst is None:
            return r.read().decode("utf-8", "replace")
        with open(dst, "wb") as f:
            shutil.copyfileobj(r, f)


def install(name, dest):
    """Unpack one snapshot; return its executable."""
    file = dest / name
    fetch(LISTING + name, file)
    if sys.platform == "win32":
        with zipfile.ZipFile(file) as z:
            z.extractall(dest / "unpacked")
        return next((dest / "unpacked").rglob("openscad.com"))
    if sys.platform == "darwin":
        mount = dest / "mount"
        subprocess.run(["hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", str(mount), str(file)], check=True)
        try:
            app = next(mount.glob("*.app"))
            shutil.copytree(app, dest / app.name, symlinks=True)
        finally:
            subprocess.run(["hdiutil", "detach", str(mount)], check=False)
        return dest / app.name / "Contents" / "MacOS" / "OpenSCAD"
    file.chmod(file.stat().st_mode | stat.S_IXUSR)
    subprocess.run([str(file), "--appimage-extract"], cwd=dest, check=True, stdout=subprocess.DEVNULL)   # no FUSE needed
    return dest / "squashfs-root" / "AppRun"


def main():
    dest = Path(sys.argv[1]).resolve()
    key = "linux" if sys.platform.startswith("linux") else sys.platform
    names = {m.group(0): m.group(1) for m in re.finditer(PATTERN[key], fetch(LISTING))}
    if not names:
        sys.exit("no snapshot for this platform in " + LISTING)
    for name in sorted(names, key=names.get, reverse=True)[:3]:        # a day's build can be broken: try the one before
        work = dest / names[name]
        work.mkdir(parents=True, exist_ok=True)
        try:
            exe = install(name, work)
            r = subprocess.run([str(exe), "--version"], capture_output=True, text=True, timeout=120)
            if re.search(r"\d{4}\.\d+", r.stdout + r.stderr):
                print(exe)
                if os.environ.get("GITHUB_ENV"):
                    with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as f:
                        f.write(f"OPENSCAD={exe}\n")
                return 0
            print(f"{name}: did not run: {(r.stdout + r.stderr)[-300:]}", file=sys.stderr)
        except Exception as e:
            print(f"{name}: {e}", file=sys.stderr)
    sys.exit("no working OpenSCAD snapshot found")


if __name__ == "__main__":
    sys.exit(main())
