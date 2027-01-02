// The browser's finder/vision.py: same names, same order. The pixel work is in match.cpp; numbers and boxes come from rules.json.
export const W = 590, H = 860;
const VOTE = ['', 'a', 'b', 'neither', 'unclear', 'not_visible'], STATE = ['', 'ok', 'hidden', 'faint', 'differs', 'extra'];
const round = (x, n) => Math.round(x * 10 ** n) / 10 ** n;

export class Vision {
  constructor(wasm, rules) {
    this.m = wasm; this.K = rules.vision; this.L = rules.layouts; this.N = 64; this.out = wasm._malloc(8 * this.N * 2); this.in = wasm._malloc(8 * this.N * 2);
    const k = this.K; this.f64(this.in, [k.MIN_ART_INLIERS, k.WINDOW, k.PATTERN_POINTS, k.PATTERN_SHARE, this.L.RIM, ...k.INK.blue, ...k.INK.green, k.TINT, k.PRINT]); wasm._tune(this.in);
  }
  f64(at, a) { this.m.HEAPF64.set(a, at / 8); return at; }
  got(n) { return [...this.m.HEAPF64.subarray(this.out / 8, this.out / 8 + n)]; }
  drop(id) { this.m._drop(id); }
  // px = {d: RGBA bytes, w, h}. kind 0 SIFT, 1 ORB, 2 the picture only
  load(px, points = 2500, contrast = .02, kind = 0) { const a = this.m._malloc(px.d.length); this.m.HEAPU8.set(px.d, a); const id = this.m._load(a, px.w, px.h, points, contrast, kind, 0); this.m._free(a); return id; }

  point_size(photo) { return this.m._point_size(photo.id); }
  out_of_focus(ref, by) { return this.m._out_of_focus(ref, by); }       // the same picture with its points as a photo that far out of focus has them

  regions(layout, face) { return face === 'back' ? this.L.BACK : this.L.FRONT[layout]; }
  // the regions as match.cpp takes them, with the ones in skip marked
  table(names, spec, skip) { return this.f64(this.in, names.flatMap(n => [...(spec[n] === 'rim' ? [0, 0, 0, 0, 1] : [...spec[n], n === 'back' ? 2 : 0]), +skip.includes(n)])); }

  register(photo, ref, layout, face, ratio = .75) {
    const box = this.regions(layout, face)[face === 'front' ? 'art' : 'back'], n = this.m._reg(photo.id, ref, ratio, ...box, this.out); if (!n) return null;
    const o = this.got(11); return { id: o[10], inliers: n, M: o.slice(0, 9), zoom: o[9] };
  }
  text_pattern(photo, ref) { return ['', 'blue', 'green', 'neither', 'unclear'][this.m._text_pattern(photo.id, ref)]; }       // with ink_colour
  refine(reg, ref) { this.m._refine(reg.id, ref, this.out); const o = this.got(10); reg.M = o.slice(0, 9); return o[9]; }       // returns blur_of
  hide_glare(reg, refs, blur) { new Int32Array(this.m.HEAPU8.buffer, this.in, refs.length).set(refs); this.m._hide_glare(reg.id, this.in, refs.length, blur); }
  moved(ref, T) { return this.m._moved(ref, this.f64(this.in, T)); }       // another version's picture laid on this one's
  shifted(reg, T, n) { if (!T) return { ...reg, inliers: n }; const id = this.m._shifted(reg.id, this.f64(this.in, T), this.out); return { id, inliers: n, M: this.got(9), zoom: reg.zoom }; }       // the photo laid on another version's picture
  compare(reg, a, b, layout, face, blur, skip = []) {
    const spec = this.regions(layout, face), names = Object.keys(spec); this.m._compare(reg.id, a, b, blur, this.table(names, spec, skip), names.length, this.out); const o = this.got(names.length * 2);
    return Object.fromEntries(names.map((n, i) => [n, { vote: VOTE[o[2 * i]], t: round(o[2 * i + 1], 2) }]).filter(x => x[1].vote));
  }
  likeness(reg, ref, blur) { return this.m._likeness(reg.id, ref, blur); }
  box(layout, skip) { return skip.length ? this.regions(layout, 'front')[skip[0]] : [0, 0, 0, 0]; }
  held_against(reg, ref, layout = null, skip = []) { const id = this.m._held_against(reg.id, ref, ...this.box(layout, skip), this.out), [differs, unseen, covered, cover] = this.got(4); return { id, differs, unseen, covered, cover }; }       // the masks stay in match.cpp under id, until let_go
  let_go(id) { this.m._let_go(id); }
  print_apart(reg, a, b) { return [null, 'a', 'b'][this.m._print_apart(reg.id, a, b)]; }
  foil_against(reg, ref) { return this.m._foil_against(reg.id, ref); }
  _where(x, y) { return `${y < 1 / 3 ? 'upper' : y > 2 / 3 ? 'lower' : 'middle'} ${x < 1 / 3 ? 'left' : x > 2 / 3 ? 'right' : 'centre'}`; }
  spots(at) { const o = []; for (let i = 0; i < at.length; i += 2) o.push(this._where(at[i], at[i + 1])); return o; }
  details(held, apart, least) {       // with parts and widened: the places no other photo clears, the covers one does, and the print one does
    const n = held.length, i32 = new Int32Array(this.m.HEAPU8.buffer, this.in, n + n * n); i32.set([...held, ...apart]); this.m._details(this.in, this.in + 4 * n, n, least, this.out, 20);
    const [l, g, p] = this.got(3), at = this.got(3 + 2 * (l + g + p)).slice(3); return [at.slice(0, 2 * l), at.slice(2 * l, 2 * (l + g)), at.slice(2 * (l + g))].map(a => [...new Set(this.spots(a))]);
  }
  unexplained(reg, ref, layout, blur, skip = []) { const n = this.m._strange(reg.id, ref, blur, ...this.box(layout, skip), this.out, 30); return n > 0 ? this.spots(this.got(2 * n)) : []; }
  check_regions(reg, ref, layout, blur, skip = ['art', 'border']) {
    const spec = this.regions(layout, 'front'), names = Object.keys(spec); this.m._check_regions(reg.id, ref, blur, this.table(names, spec, skip), names.length, this.out); const o = this.got(names.length * 2);
    return Object.fromEntries(names.map((n, i) => [n, { state: STATE[o[2 * i]], r: round(o[2 * i + 1], 3) }]).filter(x => x[1].state));
  }
  // border_seen and border_off in one
  border(reg, ref, layout, blur) { const spec = this.regions(layout, 'front'); this.m._border(reg.id, ref, blur, this.table(['border'], spec, []), this.out); const [seen, off] = this.got(2); return { seen: seen >= .45, off: off < 0 ? null : off }; }
  cut_shift(reg) { this.m._cut_shift(reg.id, this.out); const s = this.got(2).map(x => x === 9 ? null : round(x, 3)); return s[0] === null && s[1] === null ? null : s; }
  outline(photo, reg) {
    const [a, b, c, d, e, f, g, h, i] = reg.M, I = [e * i - f * h, c * h - b * i, b * f - c * e, f * g - d * i, a * i - c * g, c * d - a * f, d * h - e * g, b * g - a * h, a * e - b * d];
    return [[0, 0], [W, 0], [W, H], [0, H]].flatMap(([x, y]) => { const z = I[6] * x + I[7] * y + I[8]; return [(I[0] * x + I[1] * y + I[2]) / z / photo.w, (I[3] * x + I[4] * y + I[5]) / z / photo.h]; });
  }
}

export function norm_number(s) {
  const m = /([0-9]{1,3})\s*(?:\/\s*([0-9]{1,3}|(?:P?CG|ADV|DP)-?P))?/.exec((s || '').toUpperCase()); if (!m) return null; const t = m[2];
  return String(+m[1]) + (!t ? '' : t.includes('CG') ? '/PCGP' : /^[0-9]+$/.test(t) ? '/' + +t : '/' + t.replace('-', ''));
}
