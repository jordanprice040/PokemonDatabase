// The engine the way a phone runs it: ORB narrows the pictures to at most four, SIFT confirms them, and nothing is kept between searches.
import { Engine } from './engine.mjs';
export const LONG = 1000, PER = 60, PHOTO = 400, TRY = 4;
export async function phone(m, rules, pixels) {
  const e = new Engine(m, rules, pixels), keys = e.keys.filter(k => k.endsWith('|front') || !e.L.PATTERN_BACK.includes(e.items.get(k.split('|')[0]).layout));
  const group = k => { const [id, face] = k.split('|'), c = e.items.get(id); return [face, c.family, e.get(c, face === 'front' ? 'artwork' : 'character') ?? id].join('|'); };
  const D = m._malloc(keys.length * PER * 32), O = m._malloc(keys.length * PER * 4), B = m._malloc(200); let n = 0;
  for (const [i, k] of keys.entries()) { const id = e.V.load(await pixels(k), PER, 0, 1), c = m._descriptors(id, D + n * 32, PER); new Int32Array(m.HEAPU8.buffer, O + 4 * n, c).fill(i); n += c; e.V.drop(id); }
  e.shortlist = async px => {
    const id = e.V.load(px, PHOTO, 0, 1), c = m._vote(id, D, O, n, keys.length, B, B + 100), top = [...new Int32Array(m.HEAPU8.buffer, B, c)], score = [...new Float32Array(m.HEAPU8.buffer, B + 100, c)], got = new Map; e.V.drop(id);
    for (let j = 0; j < c && got.size < TRY; j++) if (score[j] > 0 && !got.has(group(keys[top[j]]))) got.set(group(keys[top[j]]), keys[top[j]]); return [...got.values()];
  };
  return e;
}
