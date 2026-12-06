"""The viewer's server: 3D view of the model, live reload, marks for Claude, and the simulator.

    python -m studio.server [--project DIR] [--port N] [--lan] [--no-watch]

- Serves viewer/ (the page), out/view/ (meshes) and the exported manifest.
- Watches model/ (and control/): when a file changes it re-exports and tells open viewers to swap meshes in.
- POST /api/marks saves the pins dropped in the viewer to out/feedback/ for Claude to read.
- GET /api/threads lists Claude's replies pinned on the model (studio.reply); POST /api/thread is the user
  closing one or answering it.
- GET /api/dimensions lists the model's plain numbers (studio.dimensions); POST /api/dimension changes one in
  the model's file, from this PC only: the viewer's sliders.
- Every POST must come from the viewer's own page (or from no page at all: a script) and carry
  Content-Type: application/json, so that a page on another website cannot write marks or drive the rig.
- When the manifest has a "control" section it runs the project's control code on a virtual rig and streams
  the result (see studio/sim/rig.py).

Standard library only.
"""
import base64
import json
import math
import mimetypes
import queue
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from . import dimensions, reply
from .export import export
from .project import STUDIO_ROOT, Project, args
from .sim.rig import Rig

PORT = 8770
# Names a request may be addressed to (the Host header). A web page can point its own hostname at 127.0.0.1 (DNS
# rebinding) and then read our answers as its own origin; refusing other names closes that.
ALLOWED_HOSTS = {"127.0.0.1", "localhost", "[::1]"}

# ---------- "Mark spots for Claude": the only thing a client can make the server write ----------
# Limits: body size, picture size, JSON shape and sizes, file count; the file names are made here (never taken
# from the request) and always land in out/feedback/.
MARKS_MAX_BODY = 8 * 1024 * 1024
MARKS_MAX_PNG = 6 * 1024 * 1024
MARKS_MAX_FILES = 400
PNG_SIGNATURE = bytes([0x89]) + b"PNG" + bytes([13, 10, 26, 10])
_marks_lock = threading.Lock()


def _no_constant(name):
    raise ValueError(f"{name} is not allowed")


def _clean(v, depth=0):
    """A size-limited copy of client JSON: dicts, lists, short strings, finite numbers, bools, None."""
    if depth > 6:
        raise ValueError("nested too deeply")
    if v is None or isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        if not math.isfinite(v) or abs(v) > 1e9:
            raise ValueError("number out of range")
        return v
    if isinstance(v, str):
        return v[:2000]
    if isinstance(v, list):
        if len(v) > 300:
            raise ValueError("list too long")
        return [_clean(x, depth + 1) for x in v]
    if isinstance(v, dict):
        if len(v) > 60:
            raise ValueError("too many fields")
        return {str(k)[:60]: _clean(x, depth + 1) for k, x in v.items()}
    raise ValueError("unexpected value")


def save_marks(feedback, raw, sender):
    """Check a /api/marks request and write it to out/feedback/; returns the JSON file's path (relative)."""
    data = json.loads(raw, parse_constant=_no_constant)
    if not isinstance(data, dict) or not isinstance(data.get("pins"), list) or not isinstance(data.get("measurements", []), list):
        raise ValueError("expected {pins: [...]}")
    if not data["pins"] and not data.get("measurements"):
        raise ValueError("no pins and no measurements")
    if len(data["pins"]) > 100 or len(data.get("measurements", [])) > 100:
        raise ValueError("at most 100 pins and 100 measurements")
    if not all(isinstance(q, dict) and isinstance(q.get("n"), int) and not isinstance(q.get("n"), bool) for q in data["pins"]):
        raise ValueError("each pin needs a number")
    png = None
    image = data.get("image")
    if image is not None:
        head = "data:image/png;base64,"
        if not isinstance(image, str) or not image.startswith(head) or len(image) > MARKS_MAX_PNG * 4 // 3 + 64:
            raise ValueError("picture must be a PNG data URL")
        png = base64.b64decode(image[len(head):], validate=True)
        if len(png) > MARKS_MAX_PNG or not png.startswith(PNG_SIGNATURE):
            raise ValueError("picture is not a PNG")
    keep = {k: _clean(data[k]) for k in ("page", "url", "context", "camera", "pins", "measurements") if k in data}
    with _marks_lock:
        feedback.mkdir(parents=True, exist_ok=True)
        if sum(1 for _ in feedback.iterdir()) >= MARKS_MAX_FILES:
            raise ValueError("out/feedback is full: empty it first")
        stamp = time.strftime("%Y%m%d-%H%M%S")
        name, i = f"marks-{stamp}", 1
        while (feedback / f"{name}.json").exists():
            i += 1
            name = f"marks-{stamp}-{i}"
        keep = {"received": time.strftime("%Y-%m-%d %H:%M:%S"), "from": sender, **keep}
        if png:
            (feedback / f"{name}.png").write_bytes(png)
            keep["picture"] = f"out/feedback/{name}.png"
        (feedback / f"{name}.json").write_text(json.dumps(keep, indent=1), encoding="utf-8")
    return f"out/feedback/{name}.json"


# ---------- the running studio: project, export state, rig, connected viewers ----------
class Studio:
    def __init__(self, project):
        self.pr = project
        self.manifest = None
        self.error = None            # last export error (text), shown in the viewer
        self.rig = None
        self.clients = set()
        self.lock = threading.Lock()

    def broadcast(self, event):
        with self.lock:
            for q in self.clients:
                q.put(event)

    def rebuild(self, force=False):
        """Export; on success take the new manifest. Either way open viewers are told."""
        try:
            m, changed = export(self.pr, force, log=lambda s: print(s, flush=True))
        except Exception as e:
            self.error = str(e)
            print(f"EXPORT FAILED\n{e}", flush=True)
            self.broadcast({"type": "error", "message": self.error})
            return False
        self.error, self.manifest = None, m
        if m.get("control"):
            if self.rig:
                self.rig.configure(m)
            else:
                self.rig = Rig(m, self.pr.root)
                self.rig.start()
        elif self.rig:
            self.rig.stop()
            self.rig = None
        self.broadcast({"type": "reload", "changed": changed})
        return True

    def _signature(self, folder, pattern):
        return tuple((str(f), f.stat().st_mtime_ns, f.stat().st_size) for f in sorted(folder.rglob(pattern)) if f.is_file()) \
            if folder.exists() else ()

    def watch(self):
        def sig():
            return (self._signature(self.pr.model, "*"), self._signature(self.pr.root / "control", "*.py"),
                    self._signature(self.pr.feedback, "threads.json") + self._signature(self.pr.view / "changes", "changes.json")
                    + self._signature(self.pr.view / "findings", "findings.json"))
        last = sig()
        while True:
            time.sleep(0.5)
            try:
                now = sig()
            except OSError:
                continue                       # a file vanished mid-scan (an editor's save): look again
            if now == last:
                continue
            time.sleep(0.3)                    # let the editor finish writing
            try:
                now = sig()
            except OSError:
                continue
            model_changed, code_changed = now[0] != last[0], now[1] != last[1]
            if now[2] != last[2]:                  # a reply from Claude, a new list of what changed, or a new run of the check
                self.broadcast({"type": "notes"})
            last = now
            if model_changed:
                print("model changed: exporting", flush=True)
                self.rebuild()
            elif code_changed and self.rig:
                print("control code changed: reloading", flush=True)
                self.rig.load_code()
                self.broadcast({"type": "control"})


STUDIO = None


def lan_ip():
    """This PC's address on the local network (no packet is sent: UDP connect only picks the route)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.168.0.1", 9))
            return s.getsockname()[0]
    except OSError:
        return socket.gethostbyname(socket.gethostname())


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _local(self):
        return self.client_address[0] in ("127.0.0.1", "::1")

    def _host_ok(self):
        host = self.headers.get("Host", "").strip().lower()
        host = host[:host.find("]") + 1] if host.startswith("[") else host.split(":")[0]      # drop the :port
        return host in ALLOWED_HOSTS

    def _origin_ok(self):
        """False for a request another website's page made. The Host check stops DNS rebinding, but a page
        on any site, open in the same browser, can still POST here: the browser sends such a request without
        asking first when its content type is a plain one, and only hides the answer. It names the page it
        came from in Origin; the viewer's own requests name this server."""
        origin = self.headers.get("Origin")
        if origin is None:
            return True                                     # not from a web page: curl, a script, a test
        return urlsplit(origin).netloc.lower() == self.headers.get("Host", "").strip().lower()

    def _json_body(self):
        """True when the body is declared as JSON. A page on another site cannot send that content type
        without the browser first asking this server's leave (a preflight), which it never gives: so this
        holds even where a browser leaves Origin out."""
        return self.headers.get("Content-Type", "").split(";")[0].strip().lower() == "application/json"

    def _send(self, code, body, ctype, cache="no-store"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", cache)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj).encode(), "application/json")

    def _file(self, base, rel, cache="no-cache"):
        """Serve base/rel, only if it really is inside base (after ../ and %2e) and is one of the viewer's file types."""
        if "\x00" in rel:
            return self._send(404, b"not found", "text/plain")
        f = (base / rel).resolve()
        if not (base.resolve() in f.parents and f.is_file() and f.suffix in (".html", ".js", ".css", ".stl", ".json", ".png", ".svg")):
            return self._send(404, b"not found", "text/plain")
        ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        if f.suffix == ".js":
            ctype = "text/javascript"
        self._send(200, f.read_bytes(), ctype, cache)

    def _events(self):
        """Server-sent events: reload / error notices, and the simulator state about 30 times a second."""
        q = queue.Queue()
        with STUDIO.lock:
            STUDIO.clients.add(q)
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            beat = time.time()
            while True:
                try:
                    ev = q.get(timeout=1 / 30 if STUDIO.rig else 5)
                except queue.Empty:
                    if STUDIO.rig:
                        ev = {"type": "state", **STUDIO.rig.state()}
                    elif time.time() - beat > 10:
                        self.wfile.write(b": still here\n\n")
                        self.wfile.flush()
                        beat = time.time()
                        continue
                    else:
                        continue
                self.wfile.write(b"data: " + json.dumps(ev).encode() + b"\n\n")
                self.wfile.flush()
        except (ConnectionError, OSError):
            pass
        finally:
            with STUDIO.lock:
                STUDIO.clients.discard(q)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, b"forbidden", "text/plain")
        path = unquote(urlsplit(self.path).path)
        if path in ("/", "/index.html"):
            return self._file(STUDIO_ROOT / "viewer", "index.html")
        if path.startswith("/viewer/"):
            return self._file(STUDIO_ROOT / "viewer", path[len("/viewer/"):])
        if path.startswith("/view/"):          # meshes carry ?v=<content hash>, so a cached copy is always right
            return self._file(STUDIO.pr.view, path[len("/view/"):], "max-age=31536000, immutable" if "v=" in self.path else "no-cache")
        if path == "/model/kinematics.js":
            return self._file(STUDIO.pr.model, "kinematics.js")
        if path == "/api/manifest":
            if STUDIO.manifest is None:
                return self._json({"error": STUDIO.error or "nothing exported yet"}, 503)
            return self._json({**STUDIO.manifest, "export_error": STUDIO.error})
        if path == "/api/state":
            return self._json(STUDIO.rig.state() if STUDIO.rig else {"error": "this model has no control software"})
        if path == "/api/threads":
            return self._json({"threads": [t for t in reply.read(STUDIO.pr.feedback) if t.get("status") != "closed"]})
        if path == "/api/dimensions":
            return self._json({"dimensions": dimensions.read(STUDIO.pr.root), "can_change": self._local()})
        if path == "/api/events":
            return self._events()
        return self._send(404, b"not found", "text/plain")

    def _body(self, limit):
        try:
            n = int(self.headers.get("Content-Length", ""))
        except ValueError:
            n = -1
        if n < 0 or n > limit:
            self.close_connection = True                    # don't read an oversized (or unsized) body
            return None
        return self.rfile.read(n)

    def do_POST(self):
        if not self._host_ok() or not self._origin_ok():
            return self._send(403, b"forbidden", "text/plain")
        if not self._json_body():
            return self._json({"error": "Content-Type must be application/json"}, 415)
        path = urlsplit(self.path).path
        if path == "/api/marks":
            raw = self._body(MARKS_MAX_BODY)
            if raw is None:
                return self._json({"error": f"needs a body of at most {MARKS_MAX_BODY // 2**20} MB"}, 413)
            try:
                return self._json({"ok": True, "saved": save_marks(STUDIO.pr.feedback, raw, "this PC" if self._local() else "another device")})
            except (ValueError, TypeError, RecursionError) as e:
                return self._json({"error": str(e)[:200]}, 400)
        if path == "/api/thread":                           # the user closes one of Claude's replies, or answers it
            raw = self._body(65536)
            if raw is None:
                return self._json({"error": "too large"}, 413)
            try:
                body = json.loads(raw, parse_constant=_no_constant)
                if not isinstance(body, dict) or not isinstance(body.get("id"), str):
                    raise ValueError("expected {id, action, text}")
                with _marks_lock:
                    t = reply.answer(STUDIO.pr.feedback, body["id"], body.get("action"), body.get("text", ""))
                STUDIO.broadcast({"type": "notes"})
                return self._json({"ok": True, "status": t["status"]})
            except (ValueError, TypeError, RecursionError) as e:
                return self._json({"error": str(e)[:200]}, 400)
        if path == "/api/dimension":
            # The one request that changes the model's files. So: from this PC only (never from another device
            # with --lan), only a number, and only into a dimension that is already in the file as a plain
            # number (studio.dimensions finds them: the request names one, it never says where to write).
            if not self._local():
                return self._json({"error": "dimensions can only be changed on the PC the viewer runs on"}, 403)
            raw = self._body(4096)
            if raw is None:
                return self._json({"error": "too large"}, 413)
            try:
                body = json.loads(raw, parse_constant=_no_constant)
                if not isinstance(body, dict) or not isinstance(body.get("id"), str):
                    raise ValueError("expected {id, value}")
                with _marks_lock:
                    _, old, new = dimensions.change(STUDIO.pr.root, body["id"], body.get("value"))
                    dimensions.note(STUDIO.pr.root, body["id"], old, new)
                return self._json({"ok": True, "from": old, "value": new})
            except (ValueError, TypeError, RecursionError, OSError) as e:
                return self._json({"error": str(e)[:200]}, 400)
        if path not in ("/api/input", "/api/mode", "/api/actuator"):
            return self._json({"error": "not found"}, 404)
        raw = self._body(65536)                             # these are small control messages
        if raw is None:
            return self._json({"error": "too large"}, 413)
        if not STUDIO.rig:
            return self._json({"error": "this model has no control software"}, 400)
        try:
            body = json.loads(raw or b"{}")
            if path == "/api/input":
                STUDIO.rig.set_input(body["id"], body["value"])
            elif path == "/api/mode":
                STUDIO.rig.set_mode(body["mode"])
            else:
                for k, v in body.items():
                    STUDIO.rig.set_target(k, v)
            return self._json({"ok": True})
        except Exception as e:
            return self._json({"error": str(e)[:200]}, 400)


def main():
    global STUDIO
    ap = args(__doc__.split("\n")[0])
    ap.add_argument("--port", type=int, default=PORT, help=f"port (default {PORT})")
    ap.add_argument("--lan", action="store_true", help="also serve the viewer to other devices on this network (e.g. a phone)")
    ap.add_argument("--no-watch", action="store_true", help="don't re-export when model files change")
    a = ap.parse_args()
    STUDIO = Studio(Project(a.project))
    if not STUDIO.rebuild():
        try:
            STUDIO.manifest = STUDIO.pr.resolved()          # show the last good export, with the error on top
        except Exception:
            pass
    if not a.no_watch:
        threading.Thread(target=STUDIO.watch, daemon=True, name="watch").start()
    if a.lan:
        ALLOWED_HOSTS.update({lan_ip(), socket.gethostname().lower()})
    try:
        srv = ThreadingHTTPServer(("0.0.0.0" if a.lan else "127.0.0.1", a.port), Handler)
    except OSError as e:
        print(f"can't listen on port {a.port} ({e}). Is the viewer already running? Try --port {a.port + 1}", file=sys.stderr)
        return 1
    srv.daemon_threads = True
    print(f"Viewer running: http://127.0.0.1:{a.port}/", flush=True)
    if a.lan:
        print(f"On this network: http://{lan_ip()}:{a.port}/", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
