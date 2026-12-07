// "Check": what python -m studio.check found (out/view/findings/findings.json), pinned on the model where it is.
// A collision is drawn in red on the part it is pinned to; a click on a problem puts the model in the pose it
// happens in and turns the camera to it.
//
// initFindings({ THREE, loader, scene, camera, view, anchor, parts, lookAt, pose })
//   anchor:  panel element the section goes after
//   parts:   the viewer's parts, by name: { mesh, ex, def }
//   lookAt:  (world point, size in mm) => void
//   pose:    joint values => true when the model could be put in that pose (not while control software drives it)
// returns { load(), frame(), data }

const WORD = { collision: "Parts overlap", wall: "Thin wall", access: "Tool blocked", insertion: "Cannot be put in", part: "Part" };

import { units } from "/viewer/units.js";

export function initFindings({ THREE, loader, scene, camera, view, anchor, parts, lookAt, pose }) {
  const RED = "#ff3b3b";
  const css = document.createElement("style");
  css.textContent = `
  .fd-label { position:absolute; transform:translate(-50%, -135%); min-width:18px; padding:1px 5px; border-radius:9px; background:${RED}; color:#fff;
              cursor:pointer; font:700 12px system-ui, sans-serif; text-align:center; box-shadow:0 0 0 1px #0008; }
  #fd_list { list-style:none; padding:0; margin:6px 0 0; }
  #fd_list li { background:#23272d; border:1px solid #33373d; border-radius:6px; padding:5px 6px; margin-bottom:5px; cursor:pointer; }
  #fd_list li.fd-hot { border-color:#d8dbe0; }
  #fd_list .fd-head { display:flex; gap:6px; align-items:baseline; }
  #fd_list .fd-n { background:${RED}; color:#fff; border-radius:9px; padding:0 6px; font-weight:700; }
  #fd_list .fd-what { flex:1; color:#8b93a0; font-size:12px; }
  #fd_list .fd-msg { margin:3px 0 0; overflow-wrap:anywhere; }
  #fd_ok { color:#5fd38d; }`;
  document.head.appendChild(css);
  const sec = document.createElement("div"); sec.className = "hide";
  sec.innerHTML = `<h2>Check</h2><div id="fd_ok"></div><ol id="fd_list"></ol><div class="note" id="fd_when"></div>`;
  anchor.after(sec);
  const $ = id => document.getElementById(id);
  const labels = document.createElement("div"); view.appendChild(labels);
  const api = { data: null, load, frame };
  let pins = [];                            // { f, obj, label, li, red }

  function clear() {
    for (const p of pins) {
      p.obj?.removeFromParent(); p.label?.remove();
      if (p.red) { p.red.removeFromParent(); p.red.geometry.dispose(); p.red.material.dispose(); }
    }
    pins = [];
  }

  units.onChange(() => load());
  async function load() {
    let d = null;
    try { const r = await fetch("/view/findings/findings.json", { cache: "no-store" }); if (r.ok) d = await r.json(); } catch (e) {}
    if (d && d.id === api.data?.id) return when();
    clear(); api.data = d;
    sec.classList.toggle("hide", !d);
    if (!d) return;
    const ol = $("fd_list"); ol.replaceChildren();
    $("fd_ok").textContent = d.passed ? "✓ All checks pass" : "";
    sec.querySelector("h2").textContent = d.passed ? "Check" : `Check: ${d.count} problem${d.count === 1 ? "" : "s"}`;
    d.problems.forEach((f, i) => {
      const pin = { f, obj: null, label: null, li: null, red: null };
      const p = parts[f.part];
      if (p && Array.isArray(f.at)) {
        pin.obj = new THREE.Mesh(new THREE.SphereGeometry(1, 14, 10), new THREE.MeshBasicMaterial({ color: RED, depthTest: false, transparent: true, opacity: 0.95 }));
        pin.obj.renderOrder = 996; pin.obj.raycast = () => {}; pin.obj.position.fromArray(f.at); p.mesh.add(pin.obj);
        pin.label = document.createElement("div"); pin.label.className = "fd-label"; pin.label.textContent = "!"; pin.label.title = units.text(f.text);
        pin.label.onclick = () => show(pin, true);
        labels.appendChild(pin.label);
      }
      if (p && f.overlap) loader.loadAsync(f.overlap).then(g => {
        if (!pins.includes(pin)) return g.dispose();
        pin.red = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: RED, emissive: RED, emissiveIntensity: 0.5, side: THREE.DoubleSide, depthTest: false, transparent: true, opacity: 0.8 }));
        pin.red.renderOrder = 995; pin.red.raycast = () => {}; p.ex.add(pin.red);
      }).catch(() => {});
      const li = pin.li = document.createElement("li");
      const head = document.createElement("div"); head.className = "fd-head";
      const n = document.createElement("span"); n.className = "fd-n"; n.textContent = "!";
      const what = document.createElement("span"); what.className = "fd-what";
      what.textContent = (WORD[f.kind] || "Problem") + " · " + (f.parts?.length ? f.parts.join(", ") : f.part || "") + (f.pose_label && f.pose_label !== "rest" ? ` · at ${f.pose_label}` : "");
      head.append(n, what);
      const msg = document.createElement("div"); msg.className = "fd-msg"; msg.textContent = units.text(f.text);
      li.append(head, msg); li.onclick = () => show(pin, false);
      ol.append(li); pins.push(pin);
    });
    when();
  }

  // Says when the check ran, and whether the model has changed since: then the list is about an older model.
  function when() {
    const d = api.data; if (!d) return;
    const stale = Object.entries(d.versions || {}).some(([n, v]) => parts[n] && !String(parts[n].def.mesh).endsWith("?v=" + v))
               || Object.keys(parts).some(n => !(n in (d.versions || {})));
    $("fd_when").textContent = `Checked ${d.made}, ${d.poses_checked} pose(s).` + (stale ? " The model has changed since: this is about the model as it was then." : "");
    sec.style.opacity = stale ? 0.6 : 1;
  }

  const wp = new THREE.Vector3();
  function show(pin, scroll) {
    for (const p of pins) p.li.classList.toggle("fd-hot", p === pin);
    if (scroll) return pin.li.scrollIntoView({ block: "nearest", behavior: "smooth" });
    const f = pin.f, p = parts[f.part];
    if (f.pose) pose(f.pose);
    if (pin.obj) requestAnimationFrame(() => requestAnimationFrame(() => lookAt(pin.obj.getWorldPosition(wp).clone(), Math.max(25, (f.size_mm || 0) * 2))));   // once the pose is drawn
    else if (p?.geo?.boundingBox) lookAt(p.mesh.localToWorld(p.geo.boundingBox.getCenter(wp).clone()), p.geo.boundingBox.getSize(new THREE.Vector3()).length() / 2);
  }
  const shown = o => { for (; o; o = o.parent) { if (!o.visible) return false; if (o === scene) return true; } return false; };
  function frame() {
    const w = view.clientWidth, h = view.clientHeight;
    for (const p of pins) {
      if (p.red) p.red.visible = p.f.part in parts && parts[p.f.part].mesh.visible;
      if (!p.obj) continue;
      const on = shown(p.obj);
      p.obj.getWorldPosition(wp);
      p.obj.scale.setScalar(camera.position.distanceTo(wp) * 0.006);
      wp.project(camera);
      const vis = on && wp.z < 1;
      p.label.style.display = vis ? "" : "none";
      if (vis) { p.label.style.left = `${(wp.x + 1) / 2 * w}px`; p.label.style.top = `${(1 - wp.y) / 2 * h}px`; }
    }
  }
  return api;
}
