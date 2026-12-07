// Millimetres or inches, for what the viewer shows. The model is in mm and stays so: its files, the coordinates,
// and everything sent to Claude. This only changes the numbers on the page, and lets a size be typed in inches.
// One choice for the whole page, remembered by the browser.
//
//   units.inch                 true when the page shows inches
//   units.set("in" | "mm")     change it (everyone who asked with onChange is told)
//   units.len(mm, digits)      "28.00 mm" or "1.102 in" (inches get one more digit)
//   units.num(mm, digits)      the same without the unit's name
//   units.toMm(v)              a number the user typed, in the unit shown, as mm
//   units.typed(mm)            a size as a number for an input box, in the unit shown
//   units.text(s)              a sentence written with "12.5 mm" in it, with those lengths in the unit shown
//   units.feature(f)           a feature's description (features.js) in the unit shown

const KEY = "scad-studio.unit", MM = 25.4;
const store = typeof localStorage !== "undefined" ? localStorage : null;
let unit = "mm";
try { if (store?.getItem(KEY) === "in") unit = "in"; } catch (e) {}
const told = new Set();

export const units = {
  get inch() { return unit === "in"; },
  get name() { return unit; },
  set(u) {
    u = u === "in" ? "in" : "mm";
    if (u === unit) return;
    unit = u;
    try { store?.setItem(KEY, u); } catch (e) {}
    for (const f of told) f(u);
  },
  onChange(f) { told.add(f); },
  num(mm, digits = 2) { return unit === "in" ? (mm / MM).toFixed(digits + 1) : (+mm).toFixed(digits); },
  len(mm, digits = 2) { return `${units.num(mm, digits)} ${unit}`; },
  toMm(v) { return unit === "in" ? v * MM : v; },
  typed(mm) { return +(unit === "in" ? mm / MM : mm).toFixed(4); },
  // Lengths only: "mm" with a ² or ³ after it (an area, a volume) is left as written.
  text(s) {
    if (unit !== "in" || !s) return s || "";
    return String(s).replace(/(-?\d+(?:\.\d+)?) ?mm(?![\w²³^])/g, (_, n) => `${(n / MM).toFixed(3)} in`);
  },
  feature(f) { return !f ? "" : unit === "in" && f.text_in ? f.text_in : f.text || ""; },
};
