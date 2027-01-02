// The engine the way a phone runs it: ORB narrows the pictures to at most four, SIFT confirms them, and nothing is kept between searches.
// The points come ready-made in rules.json (prepare.py), so a picture is only opened once a photo may show it.
import { Engine } from './engine.mjs';
export const LONG = 1000, PHOTO = 400, TRY = 4;
export function phone(m, rules, pixels) {
  const { pictures, points: packed } = rules.shortlist, points = Uint8Array.from(atob(packed), c => c.charCodeAt(0)), ahead = new Map, open = k => ahead.get(k) ?? pixels(k), e = new Engine(m, rules, open), keys = pictures.map(x => x[0]), n = points.length / 32;
  const group = k => { const [id, face] = k.split('|'), c = e.items.get(id); return [face, c.family, e.get(c, face === 'front' ? 'artwork' : 'character') ?? id].join('|'); };
  const D = m._malloc(points.length), O = m._malloc(n * 4), B = m._malloc(200); m.HEAPU8.set(points, D); new Int32Array(m.HEAPU8.buffer, O, n).set(pictures.flatMap(([, c], i) => Array(c).fill(i)));
  e.warm = list => { for (const k of list) if (!ahead.has(k)) { const p = pixels(k); p.catch?.(() => {}); ahead.set(k, p); } };       // fetched side by side, as each one is a wait
  e.shortlist = async px => {
    const id = e.V.load(px, PHOTO, 0, 1), c = m._vote(id, D, O, n, keys.length, B, B + 100), top = [...new Int32Array(m.HEAPU8.buffer, B, c)], score = [...new Float32Array(m.HEAPU8.buffer, B + 100, c)], got = new Map; e.V.drop(id);
    for (let j = 0; j < c && got.size < TRY; j++) if (score[j] > 0 && !got.has(group(keys[top[j]]))) got.set(group(keys[top[j]]), keys[top[j]]);
    e.warm(got.values()); return [...got.values()];
  };
  const release = e.release.bind(e); e.release = () => { release(); ahead.clear(); };
  return e;
}
