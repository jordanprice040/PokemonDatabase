// Holds the browser build against native.json: same cards lined up, same point counts, same alignment. Run after build.sh and prepare.py: node check.mjs
import make from './page/match.mjs'; import fs from 'fs';
const here = new URL('.', import.meta.url), m = await make(), N = JSON.parse(fs.readFileSync(new URL('native.json', here))), W = 590, H = 860, out = m._malloc(80), refs = {};
const load = (name, w, h) => { const b = fs.readFileSync(new URL(`raw/${name}.rgba`, here)), p = m._malloc(b.length); m.HEAPU8.set(b, p); const id = m._load(p, w, h, 2500, .02, 0, 0); m._free(p); return id; };
const adj = ([A, B, C, D, E, F, G, I, J]) => [E * J - F * I, C * I - B * J, B * F - C * E, F * G - D * J, A * J - C * G, C * D - A * F, D * I - E * G, B * G - A * I, A * E - B * D];
const at = (M, x, y) => { const z = M[6] * x + M[7] * y + M[8]; return [(M[0] * x + M[1] * y + M[2]) / z, (M[3] * x + M[4] * y + M[5]) / z]; };
for (const k in N.refs) refs[k] = load(`ref-${k}`, W, H);
let same = 0, counts = 0, pairs = 0; const err = [];
for (const p of N.photos) {
  const id = load(p.name, p.w, p.h); let best, top = 0;
  for (const k in refs) { const n = m._reg(id, refs[k], .75, ...N.refs[k].art, out); if (n || p.inliers[k]) { pairs++; counts += n === (p.inliers[k] || 0); } if (n > top) { top = n; best = k; } }
  if (best === p.best) same++; else console.log('different card', p.name, p.best, best);
  if (p.best) { m._reg(id, refs[p.best], .75, ...N.refs[p.best].art, out); m._refine(id, refs[p.best], out); const M = [...m.HEAPF64.subarray(out / 8, out / 8 + 9)], I = adj(p.M);
    const e = Math.max(...[[0, 0], [W, 0], [W, H], [0, H]].map(([x, y]) => { const r = at(M, ...at(I, x, y)); return Math.hypot(r[0] - x, r[1] - y); })); err.push(e); if (e > .5) console.log('alignment differs', p.name, e.toFixed(1), 'px'); }
  m._drop(id);
}
console.log(`same card ${same}/${N.photos.length}, same point count ${counts}/${pairs}, corners within half a pixel ${err.filter(e => e <= .5).length}/${err.length}`);
