// "Mark spots for Claude": drop numbered pins (tap/click) or box an area (Box mode, or Shift+drag) on the 3D view,
// type a note on each, then Send (saved by the server to out/feedback/) or Copy (plain text).
// Coordinates are reported in each part's own frame. Parts are exported at rest in the model's coordinates and only
// posed by the viewer, so that frame is the .scad model frame (model_mm), whatever the pose or explode; posed_mm is
// where the spot is on screen right now.
//
// initMarks({ THREE, renderer, scene, camera, controls, view, anchor, page, pickables, context, extra, onMode, featureOf })
//   anchor:     panel element the "Mark spots" section goes after
//   pickables:  () => [{ mesh, name, frame, ref? }]   the meshes a click can hit (not see-through); coordinates are
//               reported in ref's local frame (default: the mesh's own), labelled with `frame`
//   context:    () => object                     what the page is showing (joint values, explode, step, cut, ...)
//   extra:      optional { count(), data(), text(), draw(g, w, h) }: measurements, sent and drawn along with the pins
//   onMode:     optional mode => void          called when Pin or Box is switched on (to switch other click modes off)
//   featureOf:  optional (mesh, triangle, point in the mesh's frame, tol mm) => what the spot is on (features.js):
//               { kind, text, ..., tris | path }. Sent with the pin as "feature", and drawn on the part
// returns { frame(), stop(), drop(set, n) }: call frame once per animation frame (moves the number labels, keeps pins
// a constant size); stop() switches Pin / Box off; drop() takes away pin n of a set that was sent ("marks-<stamp>"),
// for when Claude's reply to it is shown in its place

import { units } from "/viewer/units.js";

export function initMarks({ THREE, renderer, scene, camera, controls, view, anchor, page, pickables, context, extra, onMode, featureOf }) {
  const css = document.createElement("style");
  css.textContent = `
  .mk-label { position:absolute; transform:translate(-50%, -135%); min-width:18px; padding:1px 5px; border-radius:9px; background:#ff2bd6;
              color:#fff; font:700 12px system-ui, sans-serif; text-align:center; pointer-events:none; box-shadow:0 0 0 1px #0008; }
  .mk-rect { position:absolute; border:2px dashed #ff2bd6; background:rgba(255,43,214,.08); pointer-events:none; display:none; }
  #mk_list { list-style:none; padding:0; margin:6px 0 0; }
  #mk_list li { background:#23272d; border:1px solid #33373d; border-radius:6px; padding:5px 6px; margin-bottom:5px; }
  #mk_list li .mk-head { display:flex; gap:6px; align-items:baseline; }
  #mk_list li .mk-n { background:#ff2bd6; color:#fff; border-radius:9px; padding:0 6px; font-weight:700; }
  #mk_list li .mk-what { flex:1; color:#d8dbe0; font-size:12px; }
  #mk_list li .mk-feat { color:#ff9be9; font-size:12px; margin-top:2px; }
  #mk_list li .mk-del { padding:0 7px; }
  #mk_list li input { width:100%; margin-top:4px; background:#2a2e34; color:#d8dbe0; border:1px solid #33373d; border-radius:5px; padding:4px 6px; font:inherit; }
  #mk_status { min-height:1em; }
  button.mk-on { background:#ff2bd6 !important; border-color:#ff2bd6 !important; color:#fff !important; }`;
  document.head.appendChild(css);

  const sec = document.createElement("div");
  sec.innerHTML = `<h2>Mark spots for Claude</h2>
    <div class="row"><button id="mk_pin" title="Click (or tap) a part to drop a numbered pin">Pin</button><button id="mk_box" title="Drag a box around an area (Shift+drag also works in Pin mode)">Box</button><button id="mk_send">Send to Claude</button><button id="mk_copy">Copy</button><button id="mk_clear">Clear</button></div>
    <div class="note">Pin on: click a part to drop a numbered pin: on a face, in a hole, on a round, or close to an edge to mean the edge. What the pin is on lights up. Box on (or Shift+drag): drag round an area. Type what you mean in each pin's box, then <b>Send to Claude</b> (saves the pins and a picture for Claude) or Copy (text to paste).</div>
    <ol id="mk_list"></ol><div class="note" id="mk_status"></div>`;
  anchor.after(sec);
  const $ = id => document.getElementById(id);
  const labels = document.createElement("div"); view.appendChild(labels);
  const rectEl = document.createElement("div"); rectEl.className = "mk-rect"; view.appendChild(rectEl);

  let mode = null;                       // null | "pin" | "box"
  const pins = []; let next = 1;
  const r1 = v => Math.round(v * 10) / 10;
  const arr = v => [r1(v.x), r1(v.y), r1(v.z)];
  const status = t => { $("mk_status").textContent = t; };
  const shown = o => { for (; o; o = o.parent) { if (!o.visible) return false; if (o === scene) return true; } return false; };   // visible and still in the scene

  function setMode(m) {
    mode = mode === m ? null : m;
    $("mk_pin").classList.toggle("mk-on", mode === "pin"); $("mk_box").classList.toggle("mk-on", mode === "box");
    renderer.domElement.style.cursor = mode ? "crosshair" : "";
    if (mode) onMode?.(mode);
  }
  $("mk_pin").onclick = () => setMode("pin");
  $("mk_box").onclick = () => setMode("box");

  // ---------- picking ----------
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
  function pick(cx, cy) {
    const r = renderer.domElement.getBoundingClientRect();
    ndc.set(((cx - r.left) / r.width) * 2 - 1, -((cy - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, camera);
    const list = pickables().filter(p => shown(p.mesh));
    const kept = h => [...(renderer.clippingPlanes || []), ...((h.object.material && h.object.material.clippingPlanes) || [])].every(pl => pl.distanceToPoint(h.point) >= 0);
    const hit = ray.intersectObjects(list.map(p => p.mesh), false).find(kept);       // skips what a cut plane has sliced away
    if (!hit) return null;
    const info = list.find(p => p.mesh === hit.object);
    const ref = info.ref || hit.object;
    const local = ref.worldToLocal(hit.point.clone());
    const nLocal = hit.face ? hit.face.normal.clone().transformDirection(hit.object.matrixWorld).transformDirection(ref.matrixWorld.clone().invert()) : new THREE.Vector3();
    return { hit, name: info.name, frame: info.frame, local, nLocal };
  }
  const noRay = () => {};
  function pinObject(color) {
    const m = new THREE.Mesh(new THREE.SphereGeometry(1, 14, 10), new THREE.MeshBasicMaterial({ color, depthTest: false, transparent: true, opacity: 0.95 }));
    m.renderOrder = 999; m.raycast = noRay; m.userData.mk = true;
    return m;
  }
  // The feature a pin is on, drawn on the part: its triangles tinted, or the edge as a line.
  function light(mesh, tris, path) {
    let o = null;
    if (tris?.length) {
      const src = mesh.geometry.attributes.position.array, a = new Float32Array(tris.length * 9);
      tris.forEach((t, i) => a.set(src.subarray(t * 9, t * 9 + 9), i * 9));
      const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(a, 3));
      o = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: 0xff2bd6, transparent: true, opacity: 0.3, side: THREE.DoubleSide, depthWrite: false,
                                                           polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3 }));
    } else if (path?.length > 1) {
      // a tube, so that the edge has some width on screen
      const curve = new THREE.CurvePath();
      for (let i = 0; i + 1 < path.length; i++) curve.add(new THREE.LineCurve3(new THREE.Vector3(...path[i]), new THREE.Vector3(...path[i + 1])));
      const size = new THREE.Box3().setFromPoints(path.map(q => new THREE.Vector3(...q))).getSize(new THREE.Vector3()).length();
      o = new THREE.Mesh(new THREE.TubeGeometry(curve, Math.min(600, (path.length - 1) * 2), Math.max(0.12, size * 0.006), 6, false),
                         new THREE.MeshBasicMaterial({ color: 0xff2bd6, depthTest: false, transparent: true, opacity: 0.9 }));
      o.renderOrder = 998;
    }
    if (o) { o.raycast = noRay; o.userData.mk = true; mesh.add(o); }
    return o;
  }
  function addLabel(n) { const d = document.createElement("div"); d.className = "mk-label"; d.textContent = n; labels.appendChild(d); return d; }

  function dropPin(cx, cy) {
    const p = pick(cx, cy);
    if (!p) return status("Nothing there to pin (see-through and hidden parts are skipped).");
    const obj = pinObject(0xff2bd6);
    const ws = p.hit.object.getWorldScale(new THREE.Vector3());
    const rides = Math.abs(ws.x - 1) + Math.abs(ws.y - 1) + Math.abs(ws.z - 1) < 0.01;
    if (rides) { obj.position.copy(p.local); p.hit.object.add(obj); }                                                               // rides on the part
    else { obj.position.copy(p.hit.point); scene.add(obj); }                                                                        // (stretched meshes: cable pieces)
    const pin = { n: next++, kind: "point", part: p.name, frame: p.frame, model_mm: arr(p.local), normal: arr(p.nLocal),
                  posed_mm: arr(p.hit.point), context: context(), note: "", obj, label: null };
    if (rides && featureOf && p.hit.faceIndex != null) {
      // "close to an edge" is a few pixels on screen, whatever the zoom
      const px = 2 * Math.tan(camera.fov * Math.PI / 360) * camera.position.distanceTo(p.hit.point) / renderer.domElement.clientHeight;
      let f = null;
      try { f = featureOf(p.hit.object, p.hit.faceIndex, p.hit.object.worldToLocal(p.hit.point.clone()), 7 * px); } catch (e) {}
      if (f) { const { tris, path, ...data } = f; pin.feature = data; pin.lit = light(p.hit.object, tris, path); }
    }
    pin.label = addLabel(pin.n); pins.push(pin); list(); status(`Pin ${pin.n} on ${p.name}.`);
    focusNote(pin);
  }

  function dropArea(x0, y0, x1, y1) {
    const N = 11, parts = {}, wb = new THREE.Box3();
    let centre = null, any = false;
    for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {
      const p = pick(x0 + (x1 - x0) * i / (N - 1), y0 + (y1 - y0) * j / (N - 1));
      if (!p) continue;
      any = true; wb.expandByPoint(p.hit.point);
      const q = parts[p.name] ??= { name: p.name, frame: p.frame, hits: 0, lo: p.local.clone(), hi: p.local.clone() };
      q.hits++; q.lo.min(p.local); q.hi.max(p.local);
    }
    const c = pick((x0 + x1) / 2, (y0 + y1) / 2);
    if (c) centre = { part: c.name, model_mm: arr(c.local) };
    if (!any) return status("Nothing under that box.");
    const helper = new THREE.Box3Helper(wb.clone().expandByScalar(0.5), 0xff2bd6);
    helper.material.depthTest = false; helper.renderOrder = 998; helper.raycast = noRay; scene.add(helper);
    const anchorObj = new THREE.Object3D(); wb.getCenter(anchorObj.position); scene.add(anchorObj);
    const pin = { n: next++, kind: "area", centre,
                  parts: Object.values(parts).sort((a, b) => b.hits - a.hits).map(q => ({ name: q.name, frame: q.frame, hits: q.hits, model_min_mm: arr(q.lo), model_max_mm: arr(q.hi) })),
                  posed_min_mm: arr(wb.min), posed_max_mm: arr(wb.max), context: context(), note: "", obj: anchorObj, helper, label: null };
    pin.label = addLabel(pin.n); pins.push(pin); list(); status(`Area ${pin.n}: ${pin.parts.map(q => q.name).join(", ")}.`);
    focusNote(pin);
  }

  // ---------- pointer handling (capture phase on the view: a box drag never reaches the orbit controls) ----------
  let down = null, box = null;
  view.addEventListener("pointerdown", e => {
    if (!mode || e.button !== 0 || e.target !== renderer.domElement) return;
    if (mode === "box" || e.shiftKey) {
      e.stopPropagation(); e.preventDefault();
      box = { x: e.clientX, y: e.clientY, id: e.pointerId };
      try { view.setPointerCapture(e.pointerId); } catch (err) {}
      drawRect(e.clientX, e.clientY);
    } else down = { x: e.clientX, y: e.clientY };
  }, { capture: true });
  view.addEventListener("pointermove", e => { if (box) { e.stopPropagation(); drawRect(e.clientX, e.clientY); } }, { capture: true });
  view.addEventListener("pointerup", e => {
    if (box) {
      e.stopPropagation();
      const b = box; box = null; rectEl.style.display = "none";
      try { view.releasePointerCapture(b.id); } catch (err) {}
      const x0 = Math.min(b.x, e.clientX), x1 = Math.max(b.x, e.clientX), y0 = Math.min(b.y, e.clientY), y1 = Math.max(b.y, e.clientY);
      if (x1 - x0 < 6 || y1 - y0 < 6) dropPin(e.clientX, e.clientY); else dropArea(x0, y0, x1, y1);
      return;
    }
    if (down && mode === "pin" && Math.hypot(e.clientX - down.x, e.clientY - down.y) < 5) dropPin(e.clientX, e.clientY);
    down = null;
  }, { capture: true });
  function drawRect(cx, cy) {
    const r = view.getBoundingClientRect();
    const x0 = Math.min(box.x, cx) - r.left, y0 = Math.min(box.y, cy) - r.top;
    Object.assign(rectEl.style, { display: "block", left: x0 + "px", top: y0 + "px", width: Math.abs(cx - box.x) + "px", height: Math.abs(cy - box.y) + "px" });
  }

  // ---------- list ----------
  const fmt = v => `(${v.map(x => x.toFixed(1)).join(", ")})`;
  function describe(p) {
    if (p.kind === "point") return `${p.part} at ${fmt(p.model_mm)} mm`;
    return `area: ` + p.parts.map(q => `${q.name} x ${q.model_min_mm[0]}..${q.model_max_mm[0]}, y ${q.model_min_mm[1]}..${q.model_max_mm[1]}, z ${q.model_min_mm[2]}..${q.model_max_mm[2]}`).join("; ");
  }
  units.onChange(() => list());
  function list() {
    const ol = $("mk_list"); ol.innerHTML = "";
    for (const p of pins) {
      const li = document.createElement("li");
      li.innerHTML = `<div class="mk-head"><span class="mk-n"></span><span class="mk-what"></span><button class="mk-del" title="Remove">&times;</button></div><div class="mk-feat"></div><input placeholder="What about this spot?">`;
      li.querySelector(".mk-n").textContent = p.n;
      li.querySelector(".mk-what").textContent = describe(p);
      li.querySelector(".mk-feat").textContent = p.feature ? "on: " + units.feature(p.feature) : "";
      if (p.feature) li.querySelector("input").placeholder = p.feature.kind === "edge" ? "What about this edge?" : p.feature.kind === "hole" ? "What about this hole?" : p.feature.kind === "face" ? "What about this face?" : "What about this spot?";
      const inp = li.querySelector("input"); inp.value = p.note; inp.maxLength = 1500;
      inp.oninput = () => { p.note = inp.value; };
      inp.onkeydown = e => e.stopPropagation();          // keys typed in the note never reach page shortcuts
      li.querySelector(".mk-del").onclick = () => remove(p);
      p.input = inp; ol.appendChild(li);
    }
  }
  function focusNote(p) { if (p.input && !matchMedia("(pointer: coarse)").matches) p.input.focus(); }
  function remove(p) {
    p.obj.removeFromParent(); p.helper?.removeFromParent(); p.label.remove();
    if (p.lit) { p.lit.removeFromParent(); p.lit.geometry.dispose(); p.lit.material.dispose(); }
    pins.splice(pins.indexOf(p), 1); list();
  }
  $("mk_clear").onclick = () => { for (const p of [...pins]) remove(p); next = 1; status(""); };

  // ---------- out ----------
  function payload() {
    return {
      page, url: location.pathname + location.search, context: context(),
      camera: { position: arr(camera.position), target: arr(controls.target) },
      pins: pins.map(({ obj, helper, label, input, sets, lit, ...rest }) => rest),
      ...(extra?.count() ? { measurements: extra.data() } : {}),
    };
  }
  function text() {
    const d = payload();
    const lines = [`Marks from the 3D viewer (${page}). Coordinates: each part's own frame, mm.`];
    for (const p of d.pins) lines.push(`${p.n}. ${describe(p)}${p.feature ? ` (on: ${p.feature.text})` : ""}${p.note ? ` -- "${p.note}"` : ""}`);
    if (extra?.count()) lines.push("Measurements (between the parts as posed):", ...extra.text());
    return lines.join("\n");
  }
  function screenshot() {
    renderer.render(scene, camera);                     // same task as the read-back, so no preserveDrawingBuffer needed
    const src = renderer.domElement, k = Math.min(1, 1600 / src.width);
    const c = document.createElement("canvas"); c.width = Math.round(src.width * k); c.height = Math.round(src.height * k);
    const g = c.getContext("2d"); g.drawImage(src, 0, 0, c.width, c.height);
    const v = new THREE.Vector3();
    for (const p of pins) {
      if (!shown(p.obj)) continue;
      if (p.helper) {      // the area's box, outlined on the picture
        const b = p.helper.box, xs = [], ys = [];
        for (const x of [b.min.x, b.max.x]) for (const y of [b.min.y, b.max.y]) for (const z of [b.min.z, b.max.z]) {
          v.set(x, y, z).project(camera); xs.push((v.x + 1) / 2 * c.width); ys.push((1 - v.y) / 2 * c.height);
        }
        g.strokeStyle = "#ff2bd6"; g.lineWidth = 3; g.setLineDash([8, 5]);
        g.strokeRect(Math.min(...xs), Math.min(...ys), Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)); g.setLineDash([]);
      }
      p.obj.getWorldPosition(v).project(camera);
      if (v.z > 1) continue;
      const x = (v.x + 1) / 2 * c.width, y = (1 - v.y) / 2 * c.height, R = 11;
      g.fillStyle = "#ff2bd6"; g.beginPath(); g.arc(x, y, 5, 0, 7); g.fill();
      g.beginPath(); g.arc(x, y - 18, R, 0, 7); g.fill(); g.strokeStyle = "#000a"; g.lineWidth = 1.5; g.stroke();
      g.fillStyle = "#fff"; g.font = "bold 14px system-ui, sans-serif"; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(String(p.n), x, y - 17);
    }
    extra?.draw(g, c.width, c.height);
    return c.toDataURL("image/png");
  }
  $("mk_send").onclick = async () => {
    if (!pins.length && !extra?.count()) return status("Drop a pin first (Pin, then click a part).");
    status("Sending...");
    try {
      const body = JSON.stringify({ ...payload(), image: screenshot() });
      const r = await fetch("/api/marks", { method: "POST", headers: { "Content-Type": "application/json" }, body });
      const j = await r.json().catch(() => ({}));
      if (r.ok && j.saved) for (const p of pins) (p.sets ??= []).push(j.saved.split("/").pop().replace(".json", ""));
      status(r.ok ? `Sent: ${j.saved}. Claude sees it with your next message.` : `Not sent: ${j.error || r.status}`);
    } catch (e) { status("Not sent: " + e.message); }
  };
  $("mk_copy").onclick = async () => {
    if (!pins.length && !extra?.count()) return status("Drop a pin first.");
    const t = text();
    try { await navigator.clipboard.writeText(t); return status("Copied. Paste it to Claude."); } catch (e) {}
    const ta = document.createElement("textarea"); ta.value = t; ta.style.cssText = "width:100%;height:120px;margin-top:6px";
    $("mk_status").replaceChildren("Copy this:", ta); ta.select();
    try { if (document.execCommand("copy")) status("Copied. Paste it to Claude."); } catch (e) {}
  };

  // ---------- per frame ----------
  const wp = new THREE.Vector3();
  function frame() {
    const w = view.clientWidth, h = view.clientHeight;
    for (const p of pins) {
      const on = shown(p.obj);
      p.obj.getWorldPosition(wp);
      if (p.kind === "point") p.obj.scale.setScalar(camera.position.distanceTo(wp) * 0.006);
      wp.project(camera);
      const vis = on && wp.z < 1;
      p.label.style.display = vis ? "" : "none";
      if (vis) { p.label.style.left = `${(wp.x + 1) / 2 * w}px`; p.label.style.top = `${(1 - wp.y) / 2 * h}px`; }
    }
  }
  const drop = (set, n) => { for (const p of pins.filter(p => String(p.n) === String(n) && p.sets?.includes(set))) remove(p); };
  return { frame, stop: () => { if (mode) setMode(mode); }, drop };
}
