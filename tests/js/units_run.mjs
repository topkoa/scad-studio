// Runs viewer/units.js for tests/test_inches.py:   node units_run.mjs <units.mjs>
// Prints, as JSON, what the page would show in mm and then in inches.
import { pathToFileURL } from "node:url";

const { units } = await import(pathToFileURL(process.argv[2]).href);
const told = [];
units.onChange(u => told.push(u));
const feature = { text: "hole Ø6, 10 long, axis Z", text_in: "hole Ø0.236 in, 0.394 in long, axis Z" };
const sentence = "wall 0.6 mm thick (limit 0.8 mm) over 12.5 mm² of lid; overlap 3 mm³; 5mm deep; -2.54 mm; 30 mm.";
const look = () => ({
  inch: units.inch, name: units.name, len: units.len(25.4), len1: units.len(12.7, 1), num: units.num(1.27),
  toMm: units.toMm(2), typed: units.typed(25.4), text: units.text(sentence), feature: units.feature(feature),
  plain: units.feature({ text: "curved surface" }), none: units.feature(null), empty: units.text(null),
});
const out = { mm: look() };
units.set("in"); units.set("in"); out.in = look();
units.set("furlongs"); out.back = units.name;
out.told = told;
console.log(JSON.stringify(out));
