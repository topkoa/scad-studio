// "Measure": click two spots on the model, read the distance between them.
// Each end rides on its part, so a measurement follows the joints: move a slider and the number updates. Distances
// are taken between the parts as posed, with the pull-apart ignored (an exploded view would only measure the
// explosion). Each end is also kept as a model coordinate (the .scad frame, at rest), which is what Claude gets.
//
// A click on a flat face, in a hole or on a peg also says so (features.js). Two such ends give the size people
// mean: face to face, centre to centre, centre to face, whatever spots were clicked. Beside each measurement the
// user can say what it should be: a number, sent as its target.
//
// initMeasure({ THREE, renderer, scene, camera, view, anchor, pickables, poseMatrix, onStart, featureOf })
//   anchor:      panel element the "Measure" section goes after
//   pickables:   () => [{ mesh, name }]      meshes a click can hit (visible, not see-through)
//   poseMatrix:  mesh => Matrix4             the part's posed-but-not-pulled-apart world matrix
//   onStart:     () => void                  called when Measure is switched on (to switch other click modes off)
//   featureOf:   optional (mesh, triangle, point in the mesh's frame, tol) => what the spot is on (features.js)
// returns { frame(), stop(), count(), data(), text(), draw(g, w, h) }
//   data():      what is sent with the marks; draw(): the lines, onto a 2D copy of the picture

import { units } from "/viewer/units.js";

export function initMeasure({ THREE, renderer, scene, camera, view, anchor, pickables, poseMatrix, onStart, featureOf }) {
  const COLOR = "#ffd21a", SNAP_PX = 14;
  const css = document.createElement("style");
  css.textContent = `
  .ms-label { position:absolute; transform:translate(-50%, -50%); padding:1px 6px; border-radius:9px; background:${COLOR}; color:#111;
              font:700 12px system-ui, sans-serif; white-space:nowrap; pointer-events:none; box-shadow:0 0 0 1px #0008; }
  #ms_list { list-style:none; padding:0; margin:6px 0 0; }
  #ms_list li { background:#23272d; border:1px solid #33373d; border-radius:6px; padding:5px 6px; margin-bottom:5px; }
  #ms_list .ms-head { display:flex; gap:6px; align-items:baseline; }
  #ms_list .ms-n { background:${COLOR}; color:#111; border-radius:9px; padding:0 6px; font-weight:700; }
  #ms_list .ms-d { flex:1; font-weight:700; font-variant-numeric:tabular-nums; }
  #ms_list .ms-more { color:#8b93a0; font-size:12px; font-variant-numeric:tabular-nums; }
  #ms_list .ms-del { padding:0 7px; }
  #ms_list .ms-want { display:flex; gap:6px; align-items:center; margin-top:4px; color:#8b93a0; font-size:12px; }
  #ms_list .ms-want select, #ms_list .ms-want input { width:auto; margin:0; background:#2a2e34; color:#d8dbe0; border:1px solid #33373d; border-radius:5px; padding:3px 5px; font:inherit; min-width:0; }
  #ms_list .ms-want input { width:64px; }
  #ms_list .ms-want select { flex:1; }
  #ms_list input.ms-note { width:100%; margin-top:4px; background:#2a2e34; color:#d8dbe0; border:1px solid #33373d; border-radius:5px; padding:4px 6px; font:inherit; box-sizing:border-box; }
  button.ms-on { background:${COLOR} !important; border-color:${COLOR} !important; color:#111 !important; }`;
  document.head.appendChild(css);

  const sec = document.createElement("div");
  sec.innerHTML = `<h2>Measure</h2>
    <div class="row"><button id="ms_on" title="Click two spots on the model to measure between them (Esc to stop)">Measure</button>
      <label title="Jump to the nearest corner of the surface when the click is close to one"><input type="checkbox" id="ms_snap" checked> snap to corners</label>
      <button id="ms_clear">Clear</button></div>
    <div class="note" id="ms_status">Measure on: click two spots. Numbers follow the sliders; pull-apart is ignored.</div>
    <ol id="ms_list"></ol>`;
  anchor.after(sec);
  const $ = id => document.getElementById(id);
  const labels = document.createElement("div"); view.appendChild(labels);
  const status = t => { $("ms_status").textContent = t; };

  let on = false, first = null, next = 1;
  const measures = [];
  const r2 = v => Math.round(v * 100) / 100;
  const arr = v => [r2(v.x), r2(v.y), r2(v.z)];
  const shown = o => { for (; o; o = o.parent) { if (!o.visible) return false; if (o === scene) return true; } return false; };
  const noRay = () => {};

  function dot(size = 1) {
    const m = new THREE.Mesh(new THREE.SphereGeometry(size, 12, 8), new THREE.MeshBasicMaterial({ color: COLOR, depthTest: false, transparent: true, opacity: 0.95 }));
    m.renderOrder = 997; m.raycast = noRay;
    return m;
  }
  const hover = dot(); hover.visible = false; scene.add(hover);

  function setOn(v) {
    on = v; $("ms_on").classList.toggle("ms-on", on);
    renderer.domElement.style.cursor = on ? "crosshair" : "";
    hover.visible = false;
    if (!on && first) { first.obj.removeFromParent(); first = null; }
    if (on) { onStart?.(); status("Click the first spot."); }
  }
  $("ms_on").onclick = () => setOn(!on);
  addEventListener("keydown", e => {
    if (e.key !== "Escape" || !on) return;
    if (first) { first.obj.removeFromParent(); first = null; status("Click the first spot."); } else setOn(false);
  });

  // ---------- picking (a spot on a part, optionally snapped to the nearest corner of the triangle that was hit) ----------
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(), v = new THREE.Vector3(), w = new THREE.Vector3();
  function pick(cx, cy) {
    const r = renderer.domElement.getBoundingClientRect();
    ndc.set(((cx - r.left) / r.width) * 2 - 1, -((cy - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, camera);
    const list = pickables().filter(p => shown(p.mesh));
    const kept = h => (renderer.clippingPlanes || []).every(pl => pl.distanceToPoint(h.point) >= 0);
    const hit = ray.intersectObjects(list.map(p => p.mesh), false).find(kept);
    if (!hit) return null;
    const mesh = hit.object, local = mesh.worldToLocal(hit.point.clone());
    let snapped = false;
    const pos = mesh.geometry.getAttribute("position");
    if ($("ms_snap").checked && hit.face && pos) {
      let best = SNAP_PX;
      for (const i of [hit.face.a, hit.face.b, hit.face.c]) {
        v.fromBufferAttribute(pos, i); w.copy(v).applyMatrix4(mesh.matrixWorld).project(camera);
        const d = Math.hypot((w.x - ndc.x) * r.width / 2, (w.y - ndc.y) * r.height / 2);
        if (d < best) { best = d; local.copy(v); snapped = true; }
      }
    }
    return { mesh, tri: hit.faceIndex, part: list.find(p => p.mesh === mesh).name, local, normal: hit.face ? hit.face.normal.clone() : null, snapped };
  }
  function end(p) {                       // an end point that rides on its part
    const obj = dot(); obj.position.copy(p.local); p.mesh.add(obj);
    let feature = null;
    if (featureOf && p.tri != null) try { const f = featureOf(p.mesh, p.tri, p.local, 0); if (f) { const { tris, path, ...rest } = f; feature = rest; } } catch (e) {}
    return { ...p, obj, feature };
  }

  let down = null, moved = null;
  view.addEventListener("pointerdown", e => { if (on && e.button === 0 && e.target === renderer.domElement) down = { x: e.clientX, y: e.clientY }; }, { capture: true });
  view.addEventListener("pointermove", e => { if (on && e.target === renderer.domElement) moved = { x: e.clientX, y: e.clientY }; else hover.visible = false; }, { capture: true });
  view.addEventListener("pointerleave", () => { moved = null; hover.visible = false; });
  view.addEventListener("pointerup", e => {
    if (!on || !down) return;
    const click = Math.hypot(e.clientX - down.x, e.clientY - down.y) < 5; down = null;
    if (!click) return;
    const p = pick(e.clientX, e.clientY);
    if (!p) return status("Nothing there to measure (see-through and hidden parts are skipped).");
    if (!first) { first = end(p); return status(`From ${p.part}${p.snapped ? " (corner)" : ""}. Click the second spot.`); }
    const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]),
                                new THREE.LineBasicMaterial({ color: COLOR, depthTest: false, transparent: true }));
    line.renderOrder = 996; line.raycast = noRay; line.frustumCulled = false; scene.add(line);
    const label = document.createElement("div"); label.className = "ms-label"; labels.appendChild(label);
    const m = { n: next++, a: first, b: end(p), line, label, note: "", of: "distance", want: "", wantIn: null };
    if (between(m)) m.of = "between";
    first = null; measures.push(m); list();
    status(`M${m.n}: ${units.len(values(m).distance_mm)}. Click again for another.`);
  }, { capture: true });

  // ---------- numbers ----------
  const A = new THREE.Vector3(), B = new THREE.Vector3(), N = new THREE.Vector3();
  // What an end's feature is for measuring: a plane (a flat face) or a line (the axis of a hole or a peg), as posed.
  function shape(e) {
    const f = e.feature, M = poseMatrix(e.mesh);
    if (f?.kind === "face") return { plane: true, dir: new THREE.Vector3(...f.normal).transformDirection(M), at: e.local.clone().applyMatrix4(M) };
    if (f?.kind === "hole" || f?.kind === "cylinder") return { plane: false, dir: new THREE.Vector3(...f.axis).transformDirection(M), at: new THREE.Vector3(...f.centre).applyMatrix4(M) };
    return null;
  }
  // The size between two features that are square to each other: face to face, centre to centre, centre to face.
  function between(m) {
    const a = shape(m.a), b = shape(m.b);
    if (!a || !b) return null;
    const d = b.at.clone().sub(a.at), c = Math.abs(a.dir.dot(b.dir));
    let got = null;
    if (a.plane && b.plane) got = c > 0.9998 ? { mm: Math.abs(d.dot(a.dir)), what: "face to face" } : null;
    else if (!a.plane && !b.plane) got = c > 0.9998 ? { mm: d.addScaledVector(a.dir, -d.dot(a.dir)).length(), what: "centre to centre" } : null;
    else got = c < 0.02 ? { mm: Math.abs(d.dot((a.plane ? a : b).dir)), what: "centre to face" } : null;
    // Nothing between them: both ends are on one face (or on faces level with each other), or in one hole.
    // That is two spots on a surface, and the distance between the spots is what was asked for.
    return got && got.mm > 0.01 ? got : null;
  }
  function values(m) {
    A.copy(m.a.local).applyMatrix4(poseMatrix(m.a.mesh)); B.copy(m.b.local).applyMatrix4(poseMatrix(m.b.mesh));
    const d = B.clone().sub(A);
    const out = { distance_mm: r2(d.length()), delta_mm: arr(d) };
    if (m.a.normal) { N.copy(m.a.normal).transformDirection(poseMatrix(m.a.mesh)); out.square_to_first_face_mm = r2(Math.abs(d.dot(N))); }
    const bt = between(m);
    if (bt) { out.between_features_mm = r2(bt.mm); out.between_features = bt.what; }
    return out;
  }
  // The sizes a target can be set on: [key, words, value]
  function sizes(m, val = values(m)) {
    return [
      ...(val.between_features_mm !== undefined ? [["between", val.between_features, val.between_features_mm]] : []),
      ["distance", "spot to spot", val.distance_mm],
      ["dx", "along X", Math.abs(val.delta_mm[0])], ["dy", "along Y", Math.abs(val.delta_mm[1])], ["dz", "along Z", Math.abs(val.delta_mm[2])],
      ...(val.square_to_first_face_mm !== undefined ? [["square", "square to the first face", val.square_to_first_face_mm]] : []),
    ];
  }
  const chosen = (m, val) => { const all = sizes(m, val); return all.find(s => s[0] === m.of) || all.find(s => s[0] === "distance"); };
  // What a size should be: typed in the unit the page shows, kept in mm (m.want), with what was typed when that was inches
  const wanted = m => m.want !== "" && isFinite(+m.want) ? +m.want : null;
  const wantShown = m => units.inch ? `${units.typed(wanted(m))} in` : String(wanted(m));
  function data() {
    return measures.map(m => ({
      n: m.n, note: m.note, ...values(m),
      ...(wanted(m) !== null ? { target: { of: chosen(m)[0], what: chosen(m)[1], now_mm: chosen(m)[2], want_mm: wanted(m), ...(m.wantIn !== null ? { typed: `${m.wantIn} in` } : {}) } } : {}),
      from: { part: m.a.part, model_mm: arr(m.a.local), normal: m.a.normal ? arr(m.a.normal) : null, corner: m.a.snapped, ...(m.a.feature ? { feature: m.a.feature } : {}) },
      to: { part: m.b.part, model_mm: arr(m.b.local), normal: m.b.normal ? arr(m.b.normal) : null, corner: m.b.snapped, ...(m.b.feature ? { feature: m.b.feature } : {}) },
    }));
  }
  const fmt = a => `(${a.map(x => x.toFixed(1)).join(", ")})`;
  function text() {
    return data().map(d => `M${d.n}. ${d.distance_mm.toFixed(2)} mm from ${d.from.part} ${fmt(d.from.model_mm)} to ${d.to.part} ${fmt(d.to.model_mm)}`
      + ` (dx ${d.delta_mm[0]}, dy ${d.delta_mm[1]}, dz ${d.delta_mm[2]})`
      + (d.between_features ? `; ${d.between_features} ${d.between_features_mm} mm` : "")
      + (d.target ? `; should be ${d.target.want_mm} mm${d.target.typed ? ` (typed as ${d.target.typed})` : ""} ${d.target.what} (now ${d.target.now_mm})` : "") + (d.note ? ` -- "${d.note}"` : ""));
  }

  // ---------- list ----------
  function list() {
    const ol = $("ms_list"); ol.innerHTML = "";
    for (const m of measures) {
      const li = document.createElement("li");
      li.innerHTML = `<div class="ms-head"><span class="ms-n"></span><span class="ms-d"></span><button class="ms-del" title="Remove">&times;</button></div>
        <div class="ms-more"></div>
        <div class="ms-want"><select title="Which size the number is for"></select><span>should be</span><input type="number" step="any" title="What this size should be. Sent to Claude as the target"></div>
        <input class="ms-note" placeholder="Anything to add? (sent with the marks)">`;
      li.querySelector(".ms-n").textContent = "M" + m.n;
      m.dEl = li.querySelector(".ms-d"); m.moreEl = li.querySelector(".ms-more");
      const sel = li.querySelector("select"), want = li.querySelector(".ms-want input");
      for (const [key, words] of sizes(m)) { const o = document.createElement("option"); o.value = key; o.textContent = words; sel.append(o); }
      sel.value = chosen(m)[0]; sel.onchange = () => { m.of = sel.value; };
      want.placeholder = units.name; want.value = wanted(m) === null ? "" : units.typed(wanted(m));
      want.oninput = () => {
        const ok = want.value !== "" && isFinite(+want.value);
        m.want = ok ? String(+units.toMm(+want.value).toFixed(4)) : ""; m.wantIn = ok && units.inch ? +want.value : null;
      };
      want.onkeydown = e => e.stopPropagation();
      const inp = li.querySelector(".ms-note"); inp.value = m.note; inp.maxLength = 1500;
      inp.oninput = () => { m.note = inp.value; };
      inp.onkeydown = e => e.stopPropagation();
      li.querySelector(".ms-del").onclick = () => remove(m);
      ol.appendChild(li);
    }
  }
  units.onChange(() => list());
  function remove(m) {
    m.a.obj.removeFromParent(); m.b.obj.removeFromParent(); m.line.removeFromParent(); m.line.geometry.dispose(); m.label.remove();
    measures.splice(measures.indexOf(m), 1); list();
  }
  $("ms_clear").onclick = () => { for (const m of [...measures]) remove(m); next = 1; if (first) { first.obj.removeFromParent(); first = null; } };

  // ---------- per frame ----------
  const pa = new THREE.Vector3(), pb = new THREE.Vector3(), mid = new THREE.Vector3();
  const scale = (o, p) => o.scale.setScalar(camera.position.distanceTo(p) * 0.005);
  function frame() {
    const vw = view.clientWidth, vh = view.clientHeight;
    if (on && moved) {
      const p = pick(moved.x, moved.y); moved = null;
      hover.visible = !!p;
      if (p) { hover.position.copy(p.local).applyMatrix4(p.mesh.matrixWorld); scale(hover, hover.position); hover.material.opacity = p.snapped ? 0.95 : 0.5; }
    }
    if (first) { first.obj.getWorldPosition(pa); scale(first.obj, pa); }
    for (const m of measures) {
      const vis = shown(m.a.obj) && shown(m.b.obj);
      m.a.obj.getWorldPosition(pa); m.b.obj.getWorldPosition(pb);
      scale(m.a.obj, pa); scale(m.b.obj, pb);
      m.line.visible = vis;
      const g = m.line.geometry.getAttribute("position"); g.setXYZ(0, pa.x, pa.y, pa.z); g.setXYZ(1, pb.x, pb.y, pb.z); g.needsUpdate = true;
      const val = values(m), size = chosen(m, val), t = units.len(size[2]) + (wanted(m) !== null ? ` → ${wantShown(m)}` : "");
      const head = size[0] === "distance" ? t : `${t} ${size[1]}`;
      if (m.dEl && m.dEl.textContent !== head) m.dEl.textContent = head;
      const more = `${m.a.part} → ${m.b.part}` + (size[0] === "distance" ? "" : ` · spot to spot ${units.num(val.distance_mm)}`) + ` · Δx ${units.num(val.delta_mm[0])}  Δy ${units.num(val.delta_mm[1])}  Δz ${units.num(val.delta_mm[2])}`
        + (val.square_to_first_face_mm !== undefined ? ` · square to first face ${units.num(val.square_to_first_face_mm)}` : "");
      if (m.moreEl && m.moreEl.textContent !== more) m.moreEl.textContent = more;
      mid.copy(pa).add(pb).multiplyScalar(0.5).project(camera);
      const lv = vis && mid.z < 1;
      m.label.style.display = lv ? "" : "none";
      if (lv) { m.label.textContent = `M${m.n}  ${t}`; m.label.style.left = `${(mid.x + 1) / 2 * vw}px`; m.label.style.top = `${(1 - mid.y) / 2 * vh}px`; }
    }
  }

  // the lines and numbers, drawn onto the picture that goes to Claude
  function draw(g, cw, ch) {
    for (const m of measures) {
      if (!shown(m.a.obj) || !shown(m.b.obj)) continue;
      m.a.obj.getWorldPosition(pa).project(camera); m.b.obj.getWorldPosition(pb).project(camera);
      if (pa.z > 1 || pb.z > 1) continue;
      const x0 = (pa.x + 1) / 2 * cw, y0 = (1 - pa.y) / 2 * ch, x1 = (pb.x + 1) / 2 * cw, y1 = (1 - pb.y) / 2 * ch;
      g.strokeStyle = COLOR; g.fillStyle = COLOR; g.lineWidth = 2.5;
      g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke();
      for (const [x, y] of [[x0, y0], [x1, y1]]) { g.beginPath(); g.arc(x, y, 4, 0, 7); g.fill(); }
      const t = `M${m.n}  ${units.len(chosen(m)[2])}` + (wanted(m) !== null ? ` → ${wantShown(m)}` : "");
      g.font = "bold 14px system-ui, sans-serif"; g.textAlign = "center"; g.textBaseline = "middle";
      const tw = g.measureText(t).width + 12, mx = (x0 + x1) / 2, my = (y0 + y1) / 2;
      g.beginPath(); g.roundRect(mx - tw / 2, my - 10, tw, 20, 10); g.fill();
      g.fillStyle = "#111"; g.fillText(t, mx, my + 1);
    }
  }

  return { frame, stop: () => { if (on) setOn(false); }, count: () => measures.length, data, text, draw };
}
