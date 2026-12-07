// "Dimensions": the model's named numbers (model/spec.scad) as sliders. Letting go of a slider, or typing a number,
// writes it to the file; the model then rebuilds as it does after any edit. Each row can be put back to the value
// it had when the page was opened.
//
// initDimensions({ anchor })
//   anchor:  panel element the section goes after
// returns { load(), built() }: load() reads the list again (after the model changed); built() when a rebuild ended

import { units } from "/viewer/units.js";

export function initDimensions({ anchor }) {
  const css = document.createElement("style");
  css.textContent = `
  #dm_sec summary { cursor:pointer; color:#8b93a0; font-size:12px; margin:2px 0 6px; }
  #dm_sec .dm-row { display:grid; grid-template-columns:minmax(0, 1fr) 62px 22px; gap:2px 6px; align-items:center; margin-bottom:6px; }
  #dm_sec .dm-name { grid-column:1 / 4; font-size:12px; color:#d8dbe0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  #dm_sec .dm-name small { color:#8b93a0; }
  #dm_sec .dm-in { color:#ffd21a; font-variant-numeric:tabular-nums; }
  #dm_sec .dm-row.dm-moved .dm-name { color:#ffd21a; }
  #dm_sec input[type=range] { width:100%; min-width:0; }
  #dm_sec input[type=number], #dm_find { background:#2a2e34; color:#d8dbe0; border:1px solid #33373d; border-radius:5px; padding:3px 5px; font:inherit; min-width:0; }
  #dm_sec input[type=number] { width:62px; box-sizing:border-box; }
  #dm_find { width:100%; box-sizing:border-box; margin-bottom:8px; }
  #dm_sec .dm-back { padding:0 5px; visibility:hidden; } #dm_sec .dm-moved .dm-back { visibility:visible; }`;
  document.head.appendChild(css);
  const sec = document.createElement("div"); sec.id = "dm_sec"; sec.className = "hide";
  sec.innerHTML = `<h2>Dimensions</h2>
    <details><summary></summary>
      <input id="dm_find" placeholder="Find a dimension" autocomplete="off">
      <div id="dm_rows"></div>
      <div class="note">Let go of a slider, or type a number: it is written to the model's file and the model rebuilds. ↺ puts a dimension back to what it was when this page opened. Claude is told what you changed.<span id="dm_unit"></span></div>
    </details><div class="note" id="dm_status"></div>`;
  anchor.after(sec);
  const $ = id => document.getElementById(id);
  const first = new Map();                  // id -> the value when the page first saw it
  const rows = new Map();                   // id -> { row, slider, box, d }
  let busy = 0, can = true;
  const status = t => { $("dm_status").textContent = t; };
  const show = v => String(+(+v).toFixed(4));

  async function load() {
    let data = null;
    try { const r = await fetch("/api/dimensions", { cache: "no-store" }); if (r.ok) data = await r.json(); } catch (e) {}
    if (!data) return;
    can = data.can_change;
    const list = data.dimensions;
    sec.classList.toggle("hide", !list.length);
    sec.querySelector("summary").textContent = `${list.length} number${list.length === 1 ? "" : "s"} you can change here`;
    $("dm_find").classList.toggle("hide", list.length < 9);
    const box = $("dm_rows"), active = document.activeElement;
    if (active && box.contains(active)) return;             // someone is typing: leave the rows alone until the next change
    box.replaceChildren(); rows.clear();
    for (const d of list) {
      if (!first.has(d.id)) first.set(d.id, d.value);
      const row = document.createElement("div"); row.className = "dm-row"; row.dataset.find = (d.id + " " + d.note).toLowerCase();
      const name = document.createElement("div"); name.className = "dm-name"; name.textContent = d.id; name.title = d.note ? `${d.id}: ${d.note}` : d.id;
      const inches = document.createElement("small"); inches.className = "dm-in"; name.append(inches);
      if (d.note) { const s = document.createElement("small"); s.textContent = "  " + d.note; name.append(s); }
      const slider = document.createElement("input"); slider.type = "range";
      const lo = Math.min(d.min, first.get(d.id)), hi = Math.max(d.max, first.get(d.id));
      slider.min = lo; slider.max = hi; slider.step = d.step; slider.value = d.value;
      const num = document.createElement("input"); num.type = "number"; num.step = d.step; num.value = show(d.value);
      const back = document.createElement("button"); back.className = "dm-back"; back.textContent = "↺"; back.title = `Back to ${show(first.get(d.id))}`;
      slider.disabled = num.disabled = !can;
      slider.oninput = () => { num.value = show(slider.value); inchOf(inches, +slider.value); };
      inchOf(inches, d.value);
      slider.onchange = () => set(d.id, +slider.value);
      num.onchange = () => { if (num.value !== "" && isFinite(+num.value)) set(d.id, +num.value); else num.value = show(d.value); };
      num.onkeydown = e => { e.stopPropagation(); if (e.key === "Enter") num.blur(); };
      back.onclick = () => set(d.id, first.get(d.id));
      row.classList.toggle("dm-moved", Math.abs(d.value - first.get(d.id)) > 1e-9);
      row.append(name, slider, num, back); box.append(row);
      rows.set(d.id, { row, slider, num, d, inches });
    }
    filter(); note();
    if (!can) status("Dimensions can be changed on the PC the viewer runs on.");
  }
  // The number in the file is not always a length (a count, an angle), so it is never converted: in inches a
  // row only says what its number would be as a length.
  function inchOf(el, v) { el.textContent = units.inch ? `  = ${+(v / 25.4).toFixed(3)} in` : ""; }
  units.onChange(() => { for (const r of rows.values()) inchOf(r.inches, +r.slider.value); note(); });
  function note() { $("dm_unit").textContent = units.inch ? " The numbers are the file's own, in mm; beside each is its size in inches (a count or an angle has none)." : ""; }
  function filter() {
    const q = $("dm_find").value.trim().toLowerCase();
    for (const r of rows.values()) r.row.classList.toggle("hide", !!q && !r.row.dataset.find.includes(q));
  }
  $("dm_find").oninput = filter;
  $("dm_find").onkeydown = e => e.stopPropagation();

  async function set(id, value) {
    const r = rows.get(id); if (!r || Math.abs(value - r.d.value) < 1e-9) return;
    status(`${id} = ${show(value)}: rebuilding...`); busy++;
    try {
      const res = await fetch("/api/dimension", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id, value }) });
      const j = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(j.error || res.status);
      r.d.value = j.value; r.slider.value = j.value; r.num.value = show(j.value); inchOf(r.inches, j.value);
      r.row.classList.toggle("dm-moved", Math.abs(j.value - first.get(id)) > 1e-9);
    } catch (e) { busy = 0; status("Not changed: " + e.message); r.slider.value = r.d.value; r.num.value = show(r.d.value); inchOf(r.inches, r.d.value); }
  }
  // A rebuild ended (well or with an error, which the page shows): the sliders are in step with the file again.
  function built(error) {
    if (busy) { busy = 0; status(error ? "The model does not build with that value: put it back (↺) or try another." : ""); }
  }
  return { load, built };
}
