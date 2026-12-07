// What a click on a mesh is on: a flat face, a hole, a cylinder, a rounded edge, a sharp edge. Worked out from the
// triangles alone, so it knows nothing about how the part was drawn: a hole is "a full ring of facets, all the
// same distance from one line, facing it". Plain numbers in and out (no three.js), so it can be tested by itself.
//
//   topology(positions)                     positions: 9 numbers per triangle (a non-indexed mesh). Do once per mesh.
//   featureAt(topo, triangle, point, tol)   the feature under `point` on that triangle; within `tol` mm of a sharp
//                                           edge, the edge. Returns { kind, text, ...sizes, tris | path }:
//     face      normal, side ("top", "front", ... when square to the axes), area_mm2, min, max
//     hole / cylinder / round    d_mm, axis, centre, length_mm, span_deg; round has inside: true for a fillet
//     edge      shape "straight" | "circle" | "path", length_mm, from, to (straight), d_mm, centre, axis (circle),
//               outside (a corner that sticks out), between: the two faces' normals
//     surface   anything else (a cone, a sphere, a sculpted shape)
//   tris: the triangles of the feature; path: the points along an edge. Both are for drawing; drop them before sending.
// Sizes are of the mesh: a hole drawn with few facets measures across its corners.

const COS = d => Math.cos(d * Math.PI / 180);
const FLAT = COS(0.6), SMOOTH = COS(40), SHARP = COS(30);
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const len = a => Math.hypot(a[0], a[1], a[2]);
const unit = a => { const l = len(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
const r2 = v => Math.round(v * 100) / 100, r3 = a => a.map(v => Math.round(v * 1000) / 1000 + 0), mm = a => a.map(v => r2(v) + 0);
const g = v => String(+v.toFixed(v >= 100 ? 0 : v >= 10 ? 1 : 2));
// Every description is written twice: `text` in mm (what Claude gets, lengths without a unit), `text_in` in inches
// for a page that shows inches. `say` writes it, given how to write a length and an area.
const inch = v => `${+(v / 25.4).toFixed(3)} in`, inch2 = v => `${+(v / 645.16).toFixed(3)} in²`;
const both = say => ({ text: say(g, v => `${g(v)} mm²`), text_in: say(inch, inch2) });

export function topology(pos) {
  const nt = Math.floor(pos.length / 9), vid = new Int32Array(nt * 3), seen = new Map(), xyz = [];
  for (let i = 0; i < nt * 3; i++) {
    const x = pos[i * 3], y = pos[i * 3 + 1], z = pos[i * 3 + 2];
    const k = Math.round(x * 2000) + "," + Math.round(y * 2000) + "," + Math.round(z * 2000);
    let id = seen.get(k);
    if (id === undefined) { id = xyz.length / 3; seen.set(k, id); xyz.push(x, y, z); }
    vid[i] = id;
  }
  const nv = xyz.length / 3, normal = new Float64Array(nt * 3), area = new Float64Array(nt);
  const V = i => [xyz[i * 3], xyz[i * 3 + 1], xyz[i * 3 + 2]];
  for (let t = 0; t < nt; t++) {
    const a = V(vid[t * 3]), n = cross(sub(V(vid[t * 3 + 1]), a), sub(V(vid[t * 3 + 2]), a)), l = len(n);
    area[t] = l / 2;
    if (l > 1e-12) { normal[t * 3] = n[0] / l; normal[t * 3 + 1] = n[1] / l; normal[t * 3 + 2] = n[2] / l; }
  }
  const nb = new Int32Array(nt * 3).fill(-1), open = new Map();          // nb[t*3+e]: the triangle across edge e (corners e, e+1)
  for (let t = 0; t < nt; t++) for (let e = 0; e < 3; e++) {
    const a = vid[t * 3 + e], b = vid[t * 3 + (e + 1) % 3];
    if (a === b) continue;
    const k = a < b ? a * nv + b : b * nv + a, o = open.get(k);
    if (o === undefined) open.set(k, t * 3 + e);
    else if (nb[o] < 0) { nb[o] = t; nb[t * 3 + e] = Math.floor(o / 3); }
  }
  return { nt, nv, vid, xyz, normal, area, nb, sharp: null };
}

const P = (T, v) => [T.xyz[v * 3], T.xyz[v * 3 + 1], T.xyz[v * 3 + 2]];
const N = (T, t) => [T.normal[t * 3], T.normal[t * 3 + 1], T.normal[t * 3 + 2]];
const corners = (T, t) => [T.vid[t * 3], T.vid[t * 3 + 1], T.vid[t * 3 + 2]];

const AXES = [["+X", [1, 0, 0], "right"], ["-X", [-1, 0, 0], "left"], ["+Y", [0, 1, 0], "back"], ["-Y", [0, -1, 0], "front"], ["+Z", [0, 0, 1], "top"], ["-Z", [0, 0, -1], "bottom"]];
const square = n => AXES.find(a => dot(a[1], n) > 0.9998);                // a direction that is square to the axes
const axisName = a => { const s = square(a) || square(a.map(v => -v)); return s ? s[0][1] : `(${r3(a).join(", ")})`; };
const sideName = n => { const s = square(n); return s ? `${s[2]} (${s[0]})` : `facing (${r3(n).join(", ")})`; };

// Grow from a triangle over neighbours that pass `ok(next, from)`.
function grow(T, seed, ok) {
  const inside = new Set([seed]), todo = [seed];
  while (todo.length) {
    const t = todo.pop();
    for (let e = 0; e < 3; e++) {
      const u = T.nb[t * 3 + e];
      if (u >= 0 && !inside.has(u) && ok(u, t)) { inside.add(u); todo.push(u); }
    }
  }
  return inside;
}

function planar(T, seed) {
  const n = N(T, seed), p0 = P(T, T.vid[seed * 3]);
  return grow(T, seed, u => dot(N(T, u), n) > FLAT && Math.abs(dot(sub(P(T, T.vid[u * 3]), p0), n)) < 0.02);
}

// A ring (or part of one) of facets round one axis, all at one radius: a hole, a cylinder, a rounded edge.
function cylinder(T, seed, flat) {
  const n = N(T, seed);
  let best = null;
  const tried = [];
  for (const t of flat) for (let e = 0; e < 3; e++) {
    const u = T.nb[t * 3 + e];
    if (u < 0 || flat.has(u)) continue;
    const m = N(T, u), c = dot(n, m);
    if (c > FLAT || c < SMOOTH) continue;                                  // the next facet round the curve, not a corner
    const ea = P(T, T.vid[t * 3 + e]), eb = P(T, T.vid[t * 3 + (e + 1) % 3]), a = unit(sub(eb, ea));
    if (tried.some(x => Math.abs(dot(x.a, a)) > 0.9998 && len(sub(x.ea, ea)) < 1e-6) || tried.length >= 8) continue;
    tried.push({ a, ea });
    // Two neighbouring sides of a regular polygon: its radius from their width and the angle between them.
    const across = unit(cross(a, n));
    let lo = Infinity, hi = -Infinity;
    for (const f of flat) for (const v of corners(T, f)) { const d = dot(P(T, v), across); lo = Math.min(lo, d); hi = Math.max(hi, d); }
    const step = Math.acos(Math.max(-1, Math.min(1, c))), r = (hi - lo) / (2 * Math.sin(step / 2));
    if (!(r > 0.05 && r < 1e4)) continue;
    const far = corners(T, u).find(v => !corners(T, t).includes(v));
    const outside = dot(sub(P(T, far), ea), n) < 0;                         // the surface falls away: the axis is behind it
    const centre = add(ea, unit(add(n, m)), outside ? -r : r), tol = 0.02 + r * 0.003;
    const radial = v => { const d = sub(P(T, v), centre); return add(d, a, -dot(d, a)); };
    // On the ring: square to the axis, every corner at the radius, and as wide as the other facets (a flat
    // that runs into a curve passes the first two with a far-off axis, and fails this).
    const fits = x => {
      if (Math.abs(dot(N(T, x), a)) > 0.01) return false;
      const d = corners(T, x).map(radial);
      if (!d.every(q => Math.abs(len(q) - r) < tol)) return false;
      const turn = Math.max(...[[0, 1], [1, 2], [2, 0]].map(([i, j]) => Math.acos(Math.max(-1, Math.min(1, dot(unit(d[i]), unit(d[j])))))));
      return turn > step * 0.8 && turn < step * 1.2;
    };
    if (!fits(seed)) continue;
    const ring = grow(T, seed, (x, from) => dot(N(T, x), N(T, from)) > SMOOTH && fits(x));
    if (ring.size > (best?.ring.size || 0)) best = { ring, a, centre, r, outside };
  }
  if (!best) return null;
  const { ring, centre, outside } = best;
  let a = best.a;
  if (a[0] + a[1] + a[2] < 0) a = a.map(v => -v);                              // one way to name a line
  const u = unit(cross(a, Math.abs(a[0]) < 0.9 ? [1, 0, 0] : [0, 1, 0])), w = cross(a, u);
  const turns = new Set(), facets = [];
  let lo = Infinity, hi = -Infinity, sum = 0, count = 0;
  for (const t of ring) {
    const m = N(T, t);
    if (!facets.some(f => dot(f, m) > FLAT)) facets.push(m);
    for (const v of corners(T, t)) {
      const d = sub(P(T, v), centre), along = dot(d, a), flatd = add(d, a, -along);
      lo = Math.min(lo, along); hi = Math.max(hi, along); sum += len(flatd); count++;
      turns.add(Math.round(Math.atan2(dot(d, w), dot(d, u)) * 180 / Math.PI * 20) / 20);
    }
  }
  if (facets.length < 3) return null;
  const angles = [...turns].sort((x, y) => x - y).filter((x, i, all) => i === 0 || x - all[i - 1] > 0.2);
  if (angles.length > 1 && angles[0] + 360 - angles.at(-1) < 0.2) angles.pop();
  const gaps = angles.map((x, i) => (i + 1 < angles.length ? angles[i + 1] : angles[0] + 360) - x), widest = Math.max(...gaps);
  const typical = [...gaps].sort((x, y) => x - y)[Math.floor(gaps.length / 2)];
  const full = widest < typical * 1.6, span = full ? 360 : Math.round(360 - widest);
  if (span < 20) return null;                                                // a few facets of a gentle curve (lettering): no radius worth naming
  const r = sum / count, d_mm = r2(2 * r), length_mm = r2(hi - lo), mid = add(centre, a, (lo + hi) / 2);
  const kind = full ? (outside ? "cylinder" : "hole") : "round";
  const say = L => {
    const where = `${L(length_mm)} long, axis ${axisName(a)}`;
    return kind === "hole" ? `hole Ø${L(d_mm)}, ${where}`
         : kind === "cylinder" ? `cylinder Ø${L(d_mm)}, ${where}`
         : `${outside ? "rounded edge" : "inside round (fillet)"} R${L(r)}, ${span}°, ${where}`;
  };
  return { kind, ...both(say), d_mm, axis: r3(a), centre: mm(mid), length_mm, span_deg: span, ...(kind === "round" ? { inside: !outside } : {}), tris: [...ring] };
}

function face(T, flat, seed) {
  const n = N(T, seed);
  let area = 0; const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  for (const t of flat) {
    area += T.area[t];
    for (const v of corners(T, t)) { const p = P(T, v); for (let i = 0; i < 3; i++) { lo[i] = Math.min(lo[i], p[i]); hi[i] = Math.max(hi[i], p[i]); } }
  }
  const s = square(n), size = hi.map((v, i) => v - lo[i]);
  const say = (L, A) => {
    if (!s) return `flat face, ${sideName(n)}, ${A(area)}`;
    const k = s[1].findIndex(v => v !== 0), across = [0, 1, 2].filter(i => i !== k);
    return `flat face, ${sideName(n)}, ${L(size[across[0]])} × ${L(size[across[1]])} across, at ${"xyz"[k]} ${L(lo[k])}`;
  };
  return { kind: "face", ...both(say), normal: r3(n), ...(s ? { side: s[2] } : {}), area_mm2: r2(area), min: mm(lo), max: mm(hi), tris: [...flat] };
}

// Sharp edges at each corner: T.sharp.get(v) = [[other corner, triangle, edge], ...]
function sharpEdges(T) {
  if (T.sharp) return T.sharp;
  const map = T.sharp = new Map();
  for (let t = 0; t < T.nt; t++) for (let e = 0; e < 3; e++) {
    const u = T.nb[t * 3 + e];
    if (u < t || dot(N(T, t), N(T, u)) > SHARP) continue;
    const a = T.vid[t * 3 + e], b = T.vid[t * 3 + (e + 1) % 3];
    (map.get(a) || map.set(a, []).get(a)).push([b, t, e]);
    (map.get(b) || map.set(b, []).get(b)).push([a, t, e]);
  }
  return map;
}

function edge(T, t, e) {
  const sharp = sharpEdges(T), a = T.vid[t * 3 + e], b = T.vid[t * 3 + (e + 1) % 3];
  const path = [a, b];
  let closed = false;
  const walk = (from, at, put) => {                                         // follow the edge on while it runs nearly straight
    for (let i = 0; i < 4000; i++) {
      const d = unit(sub(P(T, at), P(T, from)));
      let next = -1, best = SMOOTH;
      for (const [o] of sharp.get(at) || []) {
        if (o === from) continue;
        const c = dot(unit(sub(P(T, o), P(T, at))), d);
        if (c > best) { best = c; next = o; }
      }
      if (next < 0) return;
      if (next === path[0] || next === path.at(-1)) { closed = true; return; }
      if (path.includes(next)) return;
      put(next); from = at; at = next;
    }
  };
  walk(a, b, v => path.push(v));
  if (!closed) walk(b, a, v => path.unshift(v));
  const pts = path.map(v => P(T, v));
  let length = 0;
  for (let i = 0; i + 1 < pts.length; i++) length += len(sub(pts[i + 1], pts[i]));
  if (closed) length += len(sub(pts[0], pts.at(-1)));
  const u = T.nb[t * 3 + e], n1 = N(T, t), n2 = N(T, u);
  const far = corners(T, u).find(v => v !== a && v !== b);
  const outside = dot(sub(P(T, far), P(T, a)), n1) < 0;
  const out = { kind: "edge", outside, between: [r3(n1), r3(n2)], length_mm: r2(length), path: (closed ? [...pts, pts[0]] : pts).map(mm) };
  const corner = `${outside ? "outside" : "inside"} corner between ${sideName(n1)} and ${sideName(n2)}`;
  const d0 = unit(sub(pts[1], pts[0]));
  if (!closed && pts.every((p, i) => i === 0 || dot(unit(sub(p, pts[i - 1])), d0) > 0.9998)) {
    return { ...out, shape: "straight", from: mm(pts[0]), to: mm(pts.at(-1)), ...both(L => `straight edge, ${L(length)} long, along ${axisName(d0)}, ${corner}`) };
  }
  if (closed && pts.length >= 6) {
    const c = pts.reduce((s, p) => add(s, p), [0, 0, 0]).map(v => v / pts.length);
    let n = [0, 0, 0];
    pts.forEach((p, i) => { n = add(n, cross(sub(p, c), sub(pts[(i + 1) % pts.length], c))); });
    n = unit(n);
    const rs = pts.map(p => len(sub(p, c))), r = rs.reduce((s, v) => s + v, 0) / rs.length, tol = Math.max(0.03, r * 0.03);
    if (rs.every(v => Math.abs(v - r) < tol) && pts.every(p => Math.abs(dot(sub(p, c), n)) < tol)) {
      return { ...out, shape: "circle", d_mm: r2(2 * r), centre: mm(c), axis: r3(n), ...both(L => `round edge Ø${L(2 * r)} about ${axisName(n)}, ${corner}`) };
    }
  }
  return { ...out, shape: "path", ...both(L => `edge, ${L(length)} long${closed ? " (a closed loop)" : ""}, ${corner}`) };
}

export function featureAt(T, t, point, tol = 0) {
  if (!(t >= 0 && t < T.nt)) return null;
  if (tol > 0 && point) {
    let best = -1, near = tol;
    for (let e = 0; e < 3; e++) {
      const u = T.nb[t * 3 + e];
      if (u < 0 || dot(N(T, t), N(T, u)) > SHARP) continue;
      const a = P(T, T.vid[t * 3 + e]), ab = sub(P(T, T.vid[t * 3 + (e + 1) % 3]), a);
      const k = Math.max(0, Math.min(1, dot(sub(point, a), ab) / (dot(ab, ab) || 1))), d = len(sub(point, add(a, ab, k)));
      if (d < near) { near = d; best = e; }
    }
    if (best >= 0) return edge(T, t, best);
  }
  const flat = planar(T, t);
  const round = cylinder(T, t, flat);
  if (round) return round;
  // One facet of a curve that is not a cylinder (a cone, a sphere): not a flat face anyone would name. A real
  // flat that runs into a curve is much bigger than the facets of the curve beside it.
  const n = N(T, t), size = set => [...set].reduce((sum, f) => sum + T.area[f], 0);
  let beside = 0;
  for (const f of flat) for (let e = 0; e < 3; e++) {
    const u = T.nb[f * 3 + e];
    if (u < 0 || flat.has(u)) continue;
    const c = dot(n, N(T, u));
    if (c < FLAT && c > SMOOTH) beside = Math.max(beside, size(planar(T, u)));
  }
  if (beside && size(flat) < beside * 3) return { kind: "surface", text: "curved surface", tris: [...grow(T, t, (x, from) => dot(N(T, x), N(T, from)) > SMOOTH && dot(N(T, x), n) > 0.5)] };
  return face(T, flat, t);
}
