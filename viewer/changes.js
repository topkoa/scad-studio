// "What changed": the list python -m studio.changes writes (out/view/changes/changes.json), drawn on the model.
// Three ways to look: Now (the model as it is), Changes (the model dimmed, added material in green, removed in
// red) and Before (the model as it was at the starting point).
//
// initChanges({ THREE, loader, anchor, parts, model, lookAt })
//   anchor:  panel element the section goes after
//   parts:   the viewer's parts, by name: { mesh, ex, geo, def }. This sets .before (the old geometry) and
//            .absent (a new part, hidden in Before) on them and swaps mesh.geometry between .geo and .before
//   model:   the group that parts no longer in the model are drawn in
//   lookAt:  (world point, size in mm) => void     turn the camera to a place
// returns { load(), apply(), mode, dim, set(mode), data }: load() fetches the list again; apply() after the
// page has replaced a part's mesh; dim is true while everything but the changes should be drawn faint

export function initChanges({ THREE, loader, anchor, parts, model, lookAt }) {
  const css = document.createElement("style");
  css.textContent = `
  #ch_sec .ch-part { background:#23272d; border:1px solid #33373d; border-radius:6px; padding:5px 6px; margin-bottom:5px; }
  #ch_sec .ch-head { display:flex; gap:6px; align-items:baseline; cursor:pointer; }
  #ch_sec .ch-name { flex:1; font-weight:600; }
  #ch_sec .ch-add { color:#5fd38d; font-variant-numeric:tabular-nums; } #ch_sec .ch-rem { color:#ff7a7a; font-variant-numeric:tabular-nums; }
  #ch_sec .ch-place { display:block; color:#aeb5c0; font-size:12px; cursor:pointer; padding:1px 0 1px 10px; font-variant-numeric:tabular-nums; }
  #ch_sec .ch-place:hover, #ch_sec .ch-head:hover .ch-name { color:#fff; text-decoration:underline; }
  #ch_note { color:#d8dbe0; }`;
  document.head.appendChild(css);
  const sec = document.createElement("div"); sec.id = "ch_sec"; sec.className = "hide";
  sec.innerHTML = `<h2>What changed</h2>
    <div class="row"><button data-ch="now" title="The model as it is">Now</button><button data-ch="diff" title="Added material in green, removed in red, the rest faint">Changes</button><button data-ch="before" title="The model as it was before the change">Before</button></div>
    <div class="note" id="ch_note"></div><div id="ch_list"></div><div class="note" id="ch_when"></div>`;
  anchor.after(sec);
  const $ = id => document.getElementById(id);
  const api = { mode: "now", dim: false, data: null, load, apply, set };
  const overlays = [];                      // { mesh, kind: "added" | "removed" | "gone" }
  const GREEN = 0x21c063, RED = 0xff3b3b;

  function material(kind) {
    const m = new THREE.MeshStandardMaterial({ color: kind === "added" ? GREEN : RED, emissive: kind === "added" ? GREEN : RED, emissiveIntensity: 0.35, roughness: 0.6,
      side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
    if (kind !== "added") { m.transparent = true; m.opacity = 0.5; m.depthWrite = false; }
    return m;
  }
  function clear() {
    for (const o of overlays) { o.mesh.removeFromParent(); o.mesh.geometry.dispose(); o.mesh.material.dispose(); o.mesh.userData.own?.dispose(); o.mesh.userData.red?.dispose(); }
    overlays.length = 0;
    for (const p of Object.values(parts)) { p.before?.dispose(); p.before = null; p.absent = false; }
  }
  function overlay(kind, geometry, parent, color) {
    const mesh = new THREE.Mesh(geometry, material(kind));
    if (kind === "gone") { mesh.userData.red = mesh.material; mesh.userData.own = new THREE.MeshStandardMaterial({ color, roughness: 0.65, side: THREE.DoubleSide }); }
    mesh.raycast = () => {}; mesh.visible = false; parent.add(mesh);
    overlays.push({ mesh, kind });
  }

  async function load() {
    let d = null;
    try { const r = await fetch("/view/changes/changes.json", { cache: "no-store" }); if (r.ok) d = await r.json(); } catch (e) {}
    const fresh = d && d.id !== api.data?.id;
    if (d && !fresh) return;
    clear(); api.data = d;
    sec.classList.toggle("hide", !d || !d.parts.length);
    if (!d || !d.parts.length) return set("now");
    const jobs = [];
    for (const r of d.parts) {
      const p = parts[r.name];
      if (r.kind === "gone") jobs.push(loader.loadAsync(r.before).then(g => overlay("gone", g, model, r.color)));
      if (!p) continue;
      if (r.kind === "new") p.absent = true;
      if (r.kind === "changed" && r.before) jobs.push(loader.loadAsync(r.before).then(g => { p.before = g; }));
      for (const kind of ["added", "removed"]) if (r[kind]) jobs.push(loader.loadAsync(r[kind]).then(g => overlay(kind, g, p.ex)));
    }
    await Promise.all(jobs.map(j => j.catch(() => {})));
    // A list not seen before opens on Changes: the point is to see at once what was done.
    let seen = null; try { seen = localStorage.getItem("scad-studio-changes"); } catch (e) {}
    try { localStorage.setItem("scad-studio-changes", d.id); } catch (e) {}
    set(seen === d.id ? "now" : "diff");
  }

  function list(d) {
    $("ch_note").textContent = d.note || "";
    const stale = Object.entries(d.versions || {}).some(([n, v]) => parts[n] && !String(parts[n].def.mesh).endsWith("?v=" + v));
    $("ch_when").textContent = (stale ? "The model has changed again since this list was made. " : "") + `Compared with the model as it was ${d.since || "at the start"}. Parts not listed are unchanged.` + (d.also?.length ? " Also: " + d.also.join("; ") + "." : "");
    const box = $("ch_list"); box.replaceChildren();
    const num = v => v >= 100 ? Math.round(v) : +v.toFixed(1);
    for (const r of d.parts) {
      const head = document.createElement("div"); head.className = "ch-head";
      const name = document.createElement("span"); name.className = "ch-name"; name.textContent = r.label || r.name; name.title = r.name;
      head.append(name);
      const tag = (cls, text) => { const s = document.createElement("span"); s.className = cls; s.textContent = text; head.append(s); };
      if (r.kind === "new") tag("ch-add", "new part");
      else if (r.kind === "gone") tag("ch-rem", "removed");
      else if (r.unclear) tag("note", "changed");
      else { if (r.added_mm3) tag("ch-add", `+${num(r.added_mm3)} mm³`); if (r.removed_mm3) tag("ch-rem", `−${num(r.removed_mm3)} mm³`); }
      head.onclick = () => focus(r, null);
      const row = document.createElement("div"); row.className = "ch-part"; row.append(head);
      for (const q of r.places || []) {
        const a = document.createElement("a"); a.className = "ch-place";
        a.textContent = `${q.what} ${num(q.mm3)} mm³, ${q.max.map((x, i) => num(x - q.min[i])).join(" × ")} mm`;
        a.title = "xyz".split("").map((ax, i) => `${ax} ${q.min[i]}..${q.max[i]}`).join(", ");
        a.onclick = () => focus(r, q);
        row.append(a);
      }
      if (r.more_places) { const s = document.createElement("span"); s.className = "ch-place"; s.textContent = `and ${r.more_places} smaller place(s)`; row.append(s); }
      box.append(row);
    }
  }

  // Turn the camera to a place (or to the whole of a part's changes), and show the changes if they are not shown.
  function focus(r, q) {
    if (api.mode === "now") set("diff");
    const p = parts[r.name], lo = new THREE.Vector3(Infinity, Infinity, Infinity), hi = lo.clone().negate();
    for (const s of q ? [q] : r.places || []) { lo.min(new THREE.Vector3(...s.min)); hi.max(new THREE.Vector3(...s.max)); }
    if (lo.x === Infinity) {
      const g = p ? p.geo : overlays.find(o => o.kind === "gone")?.mesh.geometry;
      if (!g) return;
      g.computeBoundingBox(); lo.copy(g.boundingBox.min); hi.copy(g.boundingBox.max);
    }
    const at = lo.clone().add(hi).multiplyScalar(0.5);
    if (p) p.mesh.localToWorld(at);
    lookAt(at, hi.distanceTo(lo));
  }

  function apply() {
    for (const o of overlays) {
      o.mesh.visible = o.kind === "gone" ? api.mode !== "now" : api.mode === "diff";
      if (o.kind === "gone") o.mesh.material = api.mode === "before" ? o.mesh.userData.own : o.mesh.userData.red;      // red in Changes, its own colour in Before
    }
    for (const p of Object.values(parts)) if (p.geo) p.mesh.geometry = api.mode === "before" && p.before ? p.before : p.geo;
    api.dim = api.mode === "diff";
    for (const b of sec.querySelectorAll("[data-ch]")) b.classList.toggle("on", b.dataset.ch === api.mode);
    if (api.data?.parts.length) list(api.data);
  }
  function set(mode) { api.mode = mode; apply(); }
  for (const b of sec.querySelectorAll("[data-ch]")) b.onclick = () => set(b.dataset.ch);
  return api;
}
