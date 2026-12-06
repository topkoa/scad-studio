"""Shared fixtures. The tests run the real tools (python -m studio.<tool>) on a copy of the models, so they
need OpenSCAD; without it everything except the pure-Python tests is skipped.

    pip install -r requirements.txt pytest
    python -m pytest
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

EXAMPLES = sorted(p.name for p in (REPO / "examples").iterdir() if (p / "model" / "studio.json").exists())
MODELS = ["."] + [f"examples/{n}" for n in EXAMPLES]


def _have_openscad():
    from studio import locate
    try:
        locate.openscad()
        return True
    except locate.OpenScadNotFound:
        return False


def _root_name():
    try:
        return json.loads((REPO / "model" / "studio.json").read_text(encoding="utf-8")).get("name")
    except (OSError, ValueError):
        return None


HAVE_OPENSCAD = _have_openscad()
# Tests that break the template's own example on purpose only make sense while it is still the root model.
template_model = pytest.mark.skipif(_root_name() != "hinged-box", reason="the root model is no longer the template's example")
needs_openscad = pytest.mark.skipif(not HAVE_OPENSCAD, reason="OpenSCAD not found")


def _can_draw():
    """Can OpenSCAD make a PNG here? Not on a machine without OpenGL (a Windows build server, for one)."""
    if not HAVE_OPENSCAD:
        return False
    import tempfile
    from studio.scadrun import ScadError, scad
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "probe.scad"
        src.write_text("cube(1);\n", encoding="utf-8")
        try:
            scad(["-o", Path(d) / "probe.png", "--imgsize=64,64", src])
            return True
        except ScadError:
            return False


CAN_DRAW = _can_draw()
needs_pictures = pytest.mark.skipif(not CAN_DRAW, reason="OpenSCAD cannot draw pictures on this machine (no OpenGL)")


class Result:
    def __init__(self, r):
        self.code = r.returncode
        self.out = (r.stdout or "") + (r.stderr or "")

    def ok(self):
        assert self.code == 0, self.out[-4000:]
        return self

    def fails(self, *needles):
        assert self.code != 0, "expected a failure, got exit 0:\n" + self.out[-4000:]
        for n in needles:
            assert n.lower() in self.out.lower(), f"{n!r} not in:\n{self.out[-4000:]}"
        return self


def tool(name, *args, project=None, cwd=REPO, timeout=900, input=None):
    """Run python -m studio.<name> and return its exit code and output."""
    cmd = [sys.executable, "-m", f"studio.{name}", *map(str, args)]
    if project is not None:
        cmd += ["--project", str(project)]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    return Result(subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                 timeout=timeout, env=env, input=input))


@pytest.fixture(scope="session")
def tree(tmp_path_factory):
    """A copy of the models (model/, examples/, control/) laid out as in the repository, without generated files."""
    root = tmp_path_factory.mktemp("tree")
    skip = shutil.ignore_patterns("out", "renders", "__pycache__", "printed.json")
    for d in ("model", "examples", "control"):
        if (REPO / d).exists():
            shutil.copytree(REPO / d, root / d, ignore=skip)
    return root


@pytest.fixture(scope="session")
def exported(tree):
    """Project folders, exported once per session on first use."""
    done = {}

    def get(model):
        if model not in done:
            pr = (tree / model).resolve()
            tool("export", project=pr).ok()
            done[model] = pr
        return done[model]
    return get


@pytest.fixture
def variant(tree, request):
    """A private copy of one model that a test may break: variant("examples/controlbox")."""
    made = []

    def make(model):
        src = (tree / model).resolve()
        name = "t_" + "".join(c if c.isalnum() else "_" for c in request.node.name)[:40]
        if model == ".":                                    # the root model: a sibling tree with its own model/
            dst = tree / "examples" / name
            shutil.copytree(src / "model", dst / "model")
        else:                                               # examples reach the libraries by ../../../model
            dst = tree / "examples" / name
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("out", "renders", "__pycache__"))
        made.append(dst)
        return dst
    yield make
    for d in made:
        shutil.rmtree(d, ignore_errors=True)


def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} not found in {path}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def pytest_collection_modifyitems(config, items):
    """With pytest-xdist (python -m pytest -n auto --dist loadgroup): the tests of one model share its exported
    folder, so they stay in one worker; the rest are grouped by file. Each worker has its own copy of the models."""
    if not config.pluginmanager.hasplugin("xdist"):
        return
    for item in items:
        model = getattr(getattr(item, "callspec", None), "params", {}).get("model")
        item.add_marker(pytest.mark.xdist_group(f"model {model}" if model else item.path.name))
