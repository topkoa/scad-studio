// Runs viewer/features.js on a mesh, for tests/test_features.py:
//   node features_run.mjs <features.mjs> <job.json>     job: { positions: [...], asks: [{ tri, point, tol }] }
// Prints the answers as JSON, without the triangle lists (their sizes instead).
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const { topology, featureAt } = await import(pathToFileURL(process.argv[2]).href);
const job = JSON.parse(readFileSync(process.argv[3], "utf8"));
const topo = topology(Float32Array.from(job.positions));
const out = job.asks.map(a => {
  const f = featureAt(topo, a.tri, a.point, a.tol || 0);
  if (!f) return null;
  const { tris, path, ...rest } = f;
  return { ...rest, n_tris: tris ? tris.length : 0, n_path: path ? path.length : 0 };
});
console.log(JSON.stringify(out));
