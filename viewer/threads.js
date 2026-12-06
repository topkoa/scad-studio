// "Claude's replies": the answers Claude pins on the model (python -m studio.reply), each on the spot it is about.
// A reply shows the user's note, what Claude wrote, and two ways on: OK (the thread closes and its pin goes) or
// an answer typed back (the thread opens again; Claude gets it with the user's next message).
//
// initThreads({ THREE, scene, camera, view, anchor, partMesh, lookAt, onThread })
//   anchor:    panel element the section goes after
//   partMesh:  name => the part's mesh (pins ride on it, in its own frame: model coordinates), or undefined
//   lookAt:    (world point, size in mm) => void
//   onThread:  thread => void     called for every thread shown (the page drops the user's own pin for it)
// returns { load(), frame(), threads }

const LOOK = {
  done:     { color: "#21c063", sign: "✓", word: "Done" },
  question: { color: "#ffb020", sign: "?", word: "Claude asks" },
  no:       { color: "#8b93a0", sign: "–", word: "Not changed" },
  note:     { color: "#4ea1ff", sign: "i", word: "Note" },
  open:     { color: "#ff2bd6", sign: "…", word: "Waiting for Claude" },
};

export function initThreads({ THREE, scene, camera, view, anchor, partMesh, lookAt, onThread }) {
  const css = document.createElement("style");
  css.textContent = `
  .th-label { position:absolute; transform:translate(-50%, -135%); min-width:18px; padding:1px 5px; border-radius:9px; color:#fff; cursor:pointer;
              font:700 12px system-ui, sans-serif; text-align:center; box-shadow:0 0 0 1px #0008; }
  #th_list { list-style:none; padding:0; margin:6px 0 0; }
  #th_list li { background:#23272d; border:1px solid #33373d; border-radius:6px; padding:5px 6px; margin-bottom:5px; }
  #th_list li.th-hot { border-color:#d8dbe0; }
  #th_list .th-head { display:flex; gap:6px; align-items:baseline; cursor:pointer; }
  #th_list .th-n { color:#fff; border-radius:9px; padding:0 6px; font-weight:700; }
  #th_list .th-what { flex:1; color:#8b93a0; font-size:12px; }
  #th_list .th-msg { margin:3px 0 0; white-space:pre-wrap; overflow-wrap:anywhere; }
  #th_list .th-user { color:#8b93a0; }
  #th_list .th-user::before { content:"You: "; } #th_list .th-claude::before { content:"Claude: "; color:#8b93a0; }
  #th_list .th-row { display:flex; gap:6px; margin-top:5px; }
  #th_list input { flex:1; min-width:0; background:#2a2e34; color:#d8dbe0; border:1px solid #33373d; border-radius:5px; padding:4px 6px; font:inherit; }`;
  document.head.appendChild(css);
  const sec = document.createElement("div"); sec.className = "hide";
  sec.innerHTML = `<h2>Claude's replies</h2><ol id="th_list"></ol><div class="note" id="th_status"></div>`;
  anchor.after(sec);
  const $ = id => document.getElementById(id);
  const labels = document.createElement("div"); view.appendChild(labels);
  const api = { threads: [], load, frame };
  const pins = new Map();                   // thread id -> { obj, label, li }
  const typed = new Map();                  // thread id -> text being typed (kept across a refresh of the list)
  const post = body => fetch("/api/thread", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

  async function load() {
    let list = null;
    try { const r = await fetch("/api/threads", { cache: "no-store" }); if (r.ok) list = (await r.json()).threads; } catch (e) {}
    if (!list) return;
    api.threads = list;
    for (const p of pins.values()) { p.obj?.removeFromParent(); p.label?.remove(); }
    pins.clear();
    const ol = $("th_list"); ol.replaceChildren();
    sec.classList.toggle("hide", !list.length);
    for (const t of [...list].reverse()) {                   // newest first
      const look = LOOK[t.status] || LOOK.note, pin = { obj: null, label: null, li: null };
      const mesh = t.part && Array.isArray(t.model_mm) ? partMesh(t.part) : null;
      if (mesh) {
        pin.obj = new THREE.Mesh(new THREE.SphereGeometry(1, 14, 10), new THREE.MeshBasicMaterial({ color: look.color, depthTest: false, transparent: true, opacity: 0.95 }));
        pin.obj.renderOrder = 997; pin.obj.raycast = () => {}; pin.obj.position.fromArray(t.model_mm); mesh.add(pin.obj);
        pin.label = document.createElement("div"); pin.label.className = "th-label"; pin.label.textContent = look.sign; pin.label.style.background = look.color;
        pin.label.title = t.messages?.at(-1)?.text || ""; pin.label.onclick = () => show(t, true);
        labels.appendChild(pin.label);
      }
      const li = pin.li = document.createElement("li");
      const head = document.createElement("div"); head.className = "th-head";
      const n = document.createElement("span"); n.className = "th-n"; n.textContent = look.sign; n.style.background = look.color;
      const what = document.createElement("span"); what.className = "th-what";
      what.textContent = `${look.word} · ${t.part || "no part"}${mesh || !t.part ? "" : " (no longer in the model)"}`;
      head.append(n, what); head.onclick = () => show(t, false);
      li.append(head);
      for (const m of (t.messages || []).slice(-4)) {
        const d = document.createElement("div"); d.className = "th-msg " + (m.from === "user" ? "th-user" : "th-claude"); d.textContent = m.text; li.append(d);
      }
      const row = document.createElement("div"); row.className = "th-row";
      const inp = document.createElement("input"); inp.maxLength = 1500; inp.value = typed.get(t.id) || "";
      inp.placeholder = t.status === "question" ? "Your answer" : t.status === "open" ? "Add to it" : "Not right? Say what";
      inp.oninput = () => typed.set(t.id, inp.value);
      const send = document.createElement("button"); send.textContent = "Send";
      const ok = document.createElement("button"); ok.textContent = "OK"; ok.title = "Fine as it is: close this and take its pin away";
      const act = async (action, text) => {
        $("th_status").textContent = "";
        try {
          const r = await post({ id: t.id, action, text });
          if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || r.status);
          typed.delete(t.id);
          $("th_status").textContent = action === "reopen" ? "Sent. Claude sees it with your next message." : "";
          await load();
        } catch (e) { $("th_status").textContent = "Not sent: " + e.message; }
      };
      send.onclick = () => inp.value.trim() ? act("reopen", inp.value) : inp.focus();
      inp.onkeydown = e => { e.stopPropagation(); if (e.key === "Enter") send.onclick(); };
      ok.onclick = () => act("close", "");
      row.append(inp, send, ok); li.append(row);
      ol.append(li);
      pins.set(t.id, pin);
      onThread?.(t);
    }
  }

  const wp = new THREE.Vector3();
  function show(t, scroll) {
    const pin = pins.get(t.id); if (!pin) return;
    for (const p of pins.values()) p.li.classList.toggle("th-hot", p === pin);
    if (scroll) pin.li.scrollIntoView({ block: "nearest", behavior: "smooth" });
    else if (pin.obj) lookAt(pin.obj.getWorldPosition(wp).clone(), 25);
  }
  const shown = o => { for (; o; o = o.parent) { if (!o.visible) return false; if (o === scene) return true; } return false; };
  function frame() {
    const w = view.clientWidth, h = view.clientHeight;
    for (const p of pins.values()) {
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
