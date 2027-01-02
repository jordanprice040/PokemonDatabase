// The browser's finder/engine.py: same function names, same order, same wording, so a change there can be copied across line by line.
// "ported.json" remembers which version of each Python function this was written from; prepare.py names the ones that have changed since.
// Left out on purpose: the text reader (so read_number is always null and nothing is ever "exact", see cap), the owner's private
// pictures (_from_library) and the search by words alone (_by_text), which the website already has.
import { Vision, norm_number } from './vision.mjs';
const EXACT = 'exact', PROBABLE = 'probable', LOOKALIKE = 'lookalike', INSUFFICIENT = 'insufficient', UNRELATED = 'unrelated';
const ORDER = { exact: 0, probable: 1, insufficient: 2, lookalike: 3, unrelated: 4 }, NO_NUMBER = 'none printed', uniq = a => [...new Set(a)], cap1 = s => s[0].toUpperCase() + s.slice(1);
const NAME = { card_number: 'card number', marks: 'stamp or logo', finish: 'foil pattern' }, name = f => NAME[f] ?? f;
const row = (o, k, v) => { if (!o.has(k)) o.set(k, v); return o.get(k); };       // dict.setdefault

// A Python pattern as a JavaScript one. Python's \b knows accents and Japanese, JavaScript's doesn't
const PW = '[\\p{L}\\p{N}_]', rx = (p, f = 'u') => new RegExp(p.replace(/\\b/g, `(?:(?<=${PW})(?!${PW})|(?<!${PW})(?=${PW}))`).replace(/\\([^\p{L}\p{N}.?*+()[\]{}|^$\\/])/gu, '$1'), f);
export class Claims {
  constructor(t) { this.rules = t.RULES.map(([f, v, p]) => [f, v, rx(p), rx(`\\bnot (?:a |the )?(?:${p})`)]); this.family = Object.entries(t.FAMILY).map(([k, p]) => [k, rx(p)]); this.traits = Object.entries(t.TRAITS).map(([k, p]) => [k, rx(p), rx(`(?:not (?:a )?|non-?|no )(?:${p})`)]); this.names = t.NAMES; this.who = rx(t.NAME_RX); }
  parse(text) {
    const t = (text || '').toLowerCase(), claims = new Map(); for (const [f, v, r, no] of this.rules) if (r.test(t) && !no.test(t)) row(claims, f, new Set).add(v);
    const m = /(?<![\d/])(\d{1,3}\/(?:\d{1,3}|(?:pcg|adv|dp)-?p))|(?:#|no\.? ?)(\d{1,3})(?!\d)/.exec(t), c = this.who.exec(t);
    return { fields: Object.fromEntries([...claims].filter(x => x[1].size === 1).map(([k, v]) => [k, [...v][0]])), number: m ? m[1] || m[2] : null, character: c ? this.names[c[0]] : null,
      family: this.family.find(x => x[1].test(t))?.[0] ?? null, traits: this.traits.filter(x => x[1].test(t) && !x[2].test(t)).map(x => x[0]) };
  }
}

export class Engine {
  // pixels(key) gives {d, w, h} of a reference picture 590 by 860, key "id|face". shortlist(px) may narrow the pictures to try; without it every one is tried
  constructor(wasm, rules, pixels, shortlist = null, keep = false) {
    this.R = rules; this.E = rules.engine; this.L = rules.layouts; this.V = new Vision(wasm, rules); this.C = new Claims(rules.claims); this.pixels = pixels; this.shortlist = shortlist; this.keep = keep;
    this.items = new Map(rules.items.map(c => [c.id, c])); this.keys = rules.items.flatMap(c => c.faces.map(f => c.id + '|' + f)); this.has = new Set(this.keys); this.loaded = new Map; this.regs = []; this.helds = [];
  }
  get(c, f) { return c.facts[f]?.[0] ?? null; }
  shines(c) { const f = this.get(c, 'finish'); return !!f && !this.E.PLAIN.some(p => f.startsWith(p)); }
  ref(id, face) { return this.loaded.get(id + '|' + face).id; }
  _move(a, b, face) { return this.R.moves[`${a}|${b}|${face}`] ?? null; }       // what lays b's picture on a's. Pictures of two versions are rarely cropped at the same place
  on(a, b, face) {       // b's picture in the place of a's
    const T = this._move(a, b, face), k = `${b}|${face}>${a}`; if (!T) return this.ref(b, face); if (!this.loaded.has(k)) this.loaded.set(k, { id: this.V.moved(this.ref(b, face), T), points: false }); return this.loaded.get(k).id;
  }
  async need(key, points) {       // a reference picture, with its points only when a photo has to be lined up with it
    const had = this.loaded.get(key); if (had && (had.points || !points)) return had.id; if (had) this.V.drop(had.id);
    const id = this.V.load(await this.pixels(key), 2500, .02, points ? 0 : 2); this.loaded.set(key, { id, points }); return id;
  }
  release() { for (const r of this.regs) this.V.drop(r); for (const h of this.helds) this.V.let_go(h); this.regs = []; this.helds = []; if (!this.keep) { for (const x of this.loaded.values()) this.V.drop(x.id); this.loaded.clear(); } }

  // ---- what each photo shows ----
  async look(px) {
    const list = this.shortlist ? await this.shortlist(px) : this.keys, plain = this.keys.filter(k => list.includes(k) && (k.endsWith('|front') || !this.L.PATTERN_BACK.includes(this.items.get(k.split('|')[0]).layout)));
    const photo = { w: px.w, h: px.h, id: this.V.load(px) }; this.regs.push(photo.id);
    const all = async ratio => { const o = new Map; for (const k of plain) { const [id, face] = k.split('|'), r = this.V.register(photo, await this.need(k, true), this.items.get(id).layout, face, ratio); if (r) { o.set(k, r); this.regs.push(r.id); } } return o; };
    let regs = await all(.75), back; if (!regs.size && (back = await this._pattern_back(photo))) return back;
    if (!regs.size) {       // foil and heavy blur hide points, so try once more with looser matching
      this.V.drop(photo.id); photo.id = this.V.load(px, 6000, .012); this.regs.push(photo.id); regs = await all(.85); if (!regs.size && (back = await this._pattern_back(photo))) return back;
    }
    const soft = !regs.size && this.V.point_size(photo) > 8;       // only large points
    for (const by of soft ? this.E.SOFT : []) if (!regs.size) for (const k of plain) {       // a photo out of focus has lost the points a sharp reference has, so compare it with one as soft. That names the card to photograph again, but is no proof of it
      const [id, face] = k.split('|'); if (face !== 'front') continue; const sharp = await this.need(k, true), at = `${k}~${by}`; if (!this.loaded.has(at)) this.loaded.set(at, { id: this.V.out_of_focus(sharp, by), points: true });
      const r = this.V.register(photo, this.loaded.get(at).id, this.items.get(id).layout, face, .85); if (r) { regs.set(k, r); this.regs.push(r.id); }
    }
    if (!regs.size) return { photo, face: null, regs: new Map };
    let top = null; for (const [k, r] of regs) if (!top || r.inliers > regs.get(top).inliers) top = k; const [best, face] = top.split('|'), most = regs.get(top).inliers;
    regs = new Map([...regs].filter(([k, r]) => k.endsWith('|' + face) && r.inliers >= .5 * most).map(([k, r]) => [k.split('|')[0], r]));       // only references that explain the picture about as well as the best one share its artwork
    const c = this.items.get(best), flat = { ...regs.get(best) }, blur = this.V.refine(flat, this.ref(best, face)), f = face === 'front' ? 'artwork' : 'character';
    const kin = [...this.items.values()].filter(o => this.has.has(o.id + '|' + face) && o.family === c.family && (o.id === best || this.get(o, f) === this.get(c, f))).map(o => o.id);       // every catalogued version of this card must be considered
    this.warm?.([...new Set([...kin, ...regs.keys()])].map(k => k + '|' + face).filter(k => !this.loaded.has(k))); for (const k of kin) await this.need(k + '|' + face, false); this.V.hide_glare(flat, kin.map(k => this.on(best, k, face)), blur);
    for (const k of regs.keys()) await this.need(k + '|' + face, false);
    for (const k of kin) { const r = this.V.shifted(flat, this._move(k, best, face), regs.get(k)?.inliers ?? this.R.vision.MIN_ART_INLIERS); if (r.id !== flat.id) this.regs.push(r.id); regs.set(k, r); }       // versions of one card share a layout, so they share one alignment, moved by as much as their pictures are apart
    return { photo, face, regs, best, blur, layout: c.layout, number: null, shift: face === 'front' ? this.V.cut_shift(regs.get(best)) : null, soft, pairs: new Map, firm: new Map };
  }
  async _pattern_back(photo) {
    for (const lay of [...this.L.PATTERN_BACK].sort()) {
      const ids = [...this.items.values()].filter(c => c.layout === lay && this.has.has(c.id + '|back')).map(c => c.id); if (!ids.length) continue;
      const ink = this.V.text_pattern(photo, await this.need(ids[0] + '|back', true)); if (ink) return { photo, face: 'back', regs: new Map(ids.map(k => [k, { inliers: 0 }])), best: ids[0], blur: 0, layout: lay, number: null, shift: null, ink, pairs: new Map, firm: new Map };
    }
    return null;
  }
  _firm(v, a, b) { return row(v.firm, [a.id, b.id].sort().join(' '), new Set); }
  _pair(v, a, b) {       // field -> a, b, neither, unclear or not_visible for one photo
    const turned = v.pairs.get(b.id + ' ' + a.id); if (turned) return Object.fromEntries(Object.entries(turned).map(([f, x]) => [f, { a: 'b', b: 'a' }[x] ?? x]));
    const k = a.id + ' ' + b.id; if (!v.pairs.has(k)) v.pairs.set(k, this._measure(v, a, b)); return v.pairs.get(k);
  }
  _measure(v, a, b) {
    const face = v.face; if (!this.has.has(a.id + '|' + face) || !this.has.has(b.id + '|' + face) || !v.regs.has(a.id)) return {};
    if ('ink' in v) { const x = this.get(a, 'back'), y = this.get(b, 'back'); if (x === y) return {}; const o = v.ink === x ? 'a' : v.ink === y ? 'b' : v.ink; if (o === 'a' || o === 'b') this._firm(v, a, b).add('back'); return { back: ['a', 'b', 'unclear'].includes(o) ? o : 'neither' }; }
    const foil = this.shines(a) || this.shines(b), res = this.V.compare(v.regs.get(a.id), this.ref(a.id, face), this.on(a.id, b.id, face), a.layout, face, v.blur, foil ? ['art'] : []), got = new Map, firm = this._firm(v, a, b);
    for (const [r, x] of Object.entries(res)) { const f = this.L.REGION_FIELD[r]; if (!f) continue; row(got, f, new Set).add(x.vote); if ((x.vote === 'a' || x.vote === 'b') && !(this.E.FIRM < x.t && x.t < 1 - this.E.FIRM)) firm.add(f); }
    const out = Object.fromEntries([...got].map(([f, x]) => [f, x.has('a') && x.has('b') ? 'unclear' : ['a', 'b', 'neither', 'unclear', 'not_visible'].find(k => x.has(k))]));
    if (face === 'front' && this.get(a, 'finish') && this.get(b, 'finish') && this.get(a, 'finish') !== this.get(b, 'finish')) out.finish = 'unclear';
    const f = foil && face === 'front' && v.blur < 3 ? ['printing', 'marks'].find(f => this.get(a, f) && this.get(b, f) && this.get(a, f) !== this.get(b, f) && !(f in out)) : null, who = f && this.V.print_apart(v.regs.get(a.id), this.ref(a.id, face), this.on(a.id, b.id, face)); if (who) { out[f] = who; firm.add(f); }
    return out;
  }

  // ---- verdicts ----
  async identify(photos, text = '') {
    const views = []; for (const p of photos) views.push(await this.look(p)); const said = this.C.parse(text), used = views.filter(v => v.face), fronts = used.filter(v => v.face === 'front');
    const cands = [...this.items.values()].map(c => this._judge(c, used, fronts, said, photos.length > 0)).filter(Boolean), near = fronts.length ? this._neighbours(cands) : []; if (near.length && !used.some(v => v.face === 'back')) this._unseen_back(cands, near);
    cands.sort((a, b) => ORDER[a.verdict] - ORDER[b.verdict] || b.strength - a.strength || (a.id < b.id ? -1 : 1)); const shifts = fronts.map(v => v.shift).filter(Boolean); this.release();
    return { candidates: cands, outcome: this._outcome(cands, photos, used), unpictured: near, copy: this._copy(shifts), said, photos: views.map(v => ({ face: v.face, blur: v.blur ?? null })) };
  }
  _neighbours(cands) {       // entries with no picture that a photo match can't rule out
    const near = [], { LABEL } = this.L; for (const r of cands) {
      if (r.verdict !== EXACT && r.verdict !== PROBABLE) continue; const c = this.items.get(r.id), g = f => this.get(c, f), read = !r.flags.some(f => f.includes(LABEL.card_number) || f.includes('number was read')) && 'card_number' in this.V.regions(c.layout, 'front'), mine = [];
      for (const s of this.R.unpictured) {
        const h = f => this.get(s, f); if (s.family !== c.family || !s.who.some(w => c.who.includes(w))) continue; if (h('artwork') && g('artwork') && h('artwork') !== g('artwork')) continue;
        if (read && h('card_number') && g('card_number') && this._differs('card_number', h('card_number'), g('card_number'))) continue;
        if (['border', 'back'].some(f => r.signals.some(k => k.field === f && k.source === 'photo') && h(f) && g(f) && h(f) !== g(f))) continue; mine.push({ id: s.id, title: s.title, beside: c.id });
      }
      if (mine.length) { near.push(...mine); r.flags.push(`${mine[0].title} is also on file without a picture${mine.length > 1 ? `, and so are ${mine.length - 1} more like it` : ''}, so this photo can't rule that out.`); r.verdict = PROBABLE; }
    }
    return near;
  }
  _unseen_back(cands, near) {       // a version without a picture whose only known difference may be its back: the same front fits both, so a front photo can't name either
    const back = this.E.ASK.back; for (const r of cands) {
      const c = this.items.get(r.id); for (const n of near) { if (n.beside !== c.id || !c.same_front.includes(n.id)) continue; const s = this.R.unpictured.find(x => x.id === n.id), a = this.get(c, 'back'), b = this.get(s, 'back'); if (a && b && a !== b) r.unresolved[s.id] = { item: s.title, fields: ['back'], ask: back }; }
      if (Object.keys(r.unresolved).length && (r.verdict === EXACT || r.verdict === PROBABLE)) { r.verdict = INSUFFICIENT; r.ask = back; }
    }
  }
  _judge(c, used, fronts, said, had_photo) {
    const sig = [], contra = [], need = new Map, { ASK } = this.E, g = f => this.get(c, f), seen = used.filter(v => v.regs.has(c.id)), strength = seen.reduce((n, v) => n + v.regs.get(c.id).inliers, 0);
    const same_char = said.character && said.character === g('character'), same_fam = said.family ? c.family === said.family || (this.R.claims.ALSO[said.family] || []).includes(c.family) : null;
    if (fronts.length && !fronts.some(v => v.regs.has(c.id))) {       // the front matches somebody else's artwork
      const o = this.items.get(fronts[0].best); return o.family === c.family && this.get(o, 'character') === g('character') && g('character') ? this._row(c, LOOKALIKE, 0, [], [{ field: 'artwork', text: `Same character, different artwork. The photo shows the art of ${o.title}.`, source: 'photo' }], need) : null;
    }
    if (!seen.length) {
      if (!(same_char || same_fam && !said.character) || same_fam === false) return null;
      for (const [f, v] of Object.entries(said.fields)) if (g(f) && this._differs(f, g(f), v)) contra.push({ field: f, text: `The text says ${v}; this item is ${g(f)}.`, source: 'text' });
      const n = norm_number(said.number), own = norm_number(g('card_number')); if (n && own && n !== own) contra.push({ field: 'card_number', text: `The text gives number ${said.number}; this item is ${g('card_number')}.`, source: 'text' });
      need.set('photo', had_photo ? 'No clear photo was matched to a reference image.' : 'No photo was given, only text.'); return this._row(c, contra.length ? LOOKALIKE : INSUFFICIENT, 0, [], contra, need);
    }
    if (seen.some(v => v.face === 'front')) sig.push({ field: 'artwork', text: `Artwork lines up with the reference (${strength} matching points).`, source: 'photo' });
    else sig.push({ field: 'back', text: seen.every(v => 'ink' in v) ? 'The back has the text pattern this set shares. It does not say which character is on the front.' : `Back lines up with the reference (${strength} matching points).`, source: 'photo' });
    let by_text = false; const neither = new Set, flags = [], once = new Set;
    for (const ink of uniq(seen.filter(v => 'ink' in v).map(v => v.ink)).filter(x => x !== 'unclear' && x !== g('back')).sort()) contra.push({ field: 'back', text: ink === 'neither' ? 'The photo shows a back colour that matches none of the known versions.' : `The photo shows a ${ink} back. This item has ${this._val(c, 'back')}.`, source: 'photo' });
    const looks = seen.filter(v => v.face === 'front').map(v => [v, this._looks(c, v)]), how = new Set(looks.map(x => x[1])), fits = x => this.E.FITS.includes(x), only = (...a) => [...how].every(x => a.includes(x)), pics = this._distinct(looks.filter(([, x]) => fits(x) || ![...how].some(fits)).map(x => x[0]), c.id);
    for (const s of this.items.values()) {
      if (s.id === c.id || s.family !== c.family || !seen.some(v => v.regs.has(s.id))) continue;
      if (fronts.length && !fronts.some(v => v.regs.has(s.id))) continue;       // a shared back does not make another character a rival
      const votes = new Map, h = f => this.get(s, f); for (const v of seen) for (const [f, x] of Object.entries(this._pair(v, c, s))) if (g(f) !== h(f) || x === 'neither' && g(f)) row(votes, f, new Set).add(x);
      const firm = v => this._firm(v, c, s), wins = [...votes].filter(([, x]) => x.has('a') && !x.has('b')).map(x => x[0]), lost = [...votes].filter(([, x]) => x.has('b') && !x.has('a')).map(x => x[0]);
      const sure = new Set(seen.flatMap(v => [...firm(v)].filter(f => ['a', 'b'].includes(this._pair(v, c, s)[f])))), close = lost.filter(f => !sure.has(f)), loses = lost.filter(f => sure.has(f));
      for (const [f, x] of votes) if (x.size === 1 && x.has('neither')) neither.add(f);
      for (const f of ['border', 'back']) if (neither.has(f) && !contra.some(k => k.field === f)) contra.push({ field: f, text: `The photo shows a ${f} colour that matches none of the known versions.`, source: 'photo' });       // nothing can hide a whole border or back
      for (const f of loses) if (!contra.some(k => k.field === f)) contra.push({ field: f, text: `The photo shows ${this._val(s, f)}. This item has ${this._val(c, f)}.`, source: 'photo' });
      for (const f of wins) { const k = sig.find(k => k.field === f); if (!k) sig.push({ field: f, text: `${cap1(name(f))} matches: ${this._val(c, f)}.`, source: 'photo', rules_out: [s.id] }); else (k.rules_out ??= []).push(s.id); }
      const clear = new Set(seen.flatMap(v => Object.entries(this._pair(v, c, s)).filter(([f]) => firm(v).has(f)).map(([f, x]) => f + x)));
      if ([...clear].some(k => k.endsWith('a') && clear.has(k.slice(0, -1) + 'b'))) { need.set('mixed', { item: s.title, fields: ['artwork'], ask: 'photos of one card at a time' }); continue; }       // one photo clearly shows this version, another clearly shows the other
      if (loses.length) continue;
      if (wins.length) {
        const w = wins.filter(f => sure.has(f)); if (!w.length) flags.push(`Close call: the ${name(wins[0])} only just looks more like this version than ${s.title}.`);
        else if (pics.length < 2 && w.every(f => this._absent(c, f))) once.add(w[0]); continue;
      }
      if (close.length) { need.set(s.id, { item: s.title, fields: close, ask: ASK[close[0]] ?? 'another photo' }); continue; }
      if (this._drawn_apart(c, s, looks)) continue;
      let diff = Object.keys(ASK).filter(f => (g(f) || h(f)) && this._differs(f, g(f), h(f))); if (!diff.length) diff = ['artwork'];
      const hint = diff.filter(f => f in said.fields && g(f) === said.fields[f] && h(f));
      if (hint.length) { by_text = true; sig.push({ field: hint[0], text: `The text says ${name(hint[0])} is ${g(hint[0])}. Not confirmed by a photo.`, source: 'text' }); }
      else { const k = [diff.filter(f => votes.has(f)), diff.filter(f => f === 'back'), diff].find(x => x.length); need.set(s.id, { item: s.title, fields: k, ask: k[0] === 'printing' && !('printing' in this.V.regions(c.layout, 'front')) ? this._printing_at([c, s]) : ASK[k[0]] ?? 'another photo' }); }       // where nobody has measured where to look, go by what the versions are called
    }
    for (const f of once) flags.push(`Only one photo shows that the ${f === 'printing' ? 'rarity symbol' : name(f)} is missing, and glare or a finger can hide it. Add a second photo from another angle.`);
    for (const [f, v] of Object.entries(said.fields)) if (g(f) && this._differs(f, g(f), v)) { if (sig.some(k => k.field === f && k.source === 'photo')) flags.push(`The text says ${name(f)} is ${v}, but the photo shows ${g(f)}.`); else contra.push({ field: f, text: `The text says ${v}; this item is ${g(f)}.`, source: 'text' }); }
    if (how.has('other') && [...how].some(fits)) need.set('mixed', { item: '', fields: ['artwork'], ask: 'photos of one card at a time' });       // before anything a second card could contradict
    else if (!contra.length) this._check_front(c, pics, contra, flags, need);
    for (const v of seen) if (v.face === 'front') { const odd = this.V.unexplained(v.regs.get(c.id), this.ref(c.id, 'front'), c.layout, v.blur, this.shines(c) ? ['art'] : []); if (odd.length) flags.push(`Something in the ${uniq(odd).sort().join(' and ')} is not on the reference: possibly an unlisted stamp or version, or something covering the card.`); }
    if (!contra.length && !need.has('mixed') && looks.length) {
      if (how.has('soft') && only('soft', 'weak', 'hidden')) { need.set('sharp', { item: '', fields: ['artwork'], ask: 'a sharper photo of the front' }); flags.push('The photo is too blurred to tell this item from one that looks like it.'); }
      else if (how.has('other') || how.size === 1 && how.has('weak')) { need.set('unlike', { item: '', fields: ['artwork'], ask: 'a sharp, straight photo of the front without glare or shadow' }); flags.push("Some points line up, but part of the front doesn't look like the reference. It may be another item with the same frame or logo."); }
      else if (only('hidden', 'weak')) { need.set('hidden', { item: '', fields: ['artwork'], ask: 'a photo of the whole front without glare or shadow' }); flags.push('Too much of the front is hidden by glare or shadow, or is outside the photo.'); }
      else if (how.has('detail') || how.has('covered')) {
        const [left, gone, apart] = this._details(c, looks.filter(x => fits(x[1])).map(x => x[0]));
        if (apart.length) { need.set('mixed', { item: '', fields: ['artwork'], ask: `photos of one card at a time, with nothing over the ${apart[0]}` }); flags.push(`The photos disagree about the ${apart.join(' and ')}. They may show two different cards.`); }
        else if (left.length) { need.set('detail', { item: '', fields: ['artwork'], ask: `a second photo of the front from another angle, with nothing over the ${left[0]}` }); flags.push(`The ${left.join(' and ')} doesn't look like the reference. It may be another version, or something covering the card.`); }
        else if (gone.length) flags.push(`Something covers the ${gone.join(' and ')} in one photo. Another photo shows that part as it should be.`);
      }
    }
    if (pics.length && !Object.keys(this.V.regions(c.layout, 'front')).some(r => r !== 'border' && r !== 'art')) {       // a kind of card nobody has measured
      if (this.shines(c)) { need.set('unchecked', { item: '', fields: ['printing'], ask: 'close-ups of the lettering and small print, and compare them with the reference yourself' }); flags.push('On this foil, only the outline of the picture was compared. Another version may look the same here.'); }
      else flags.push('The number and small print were not checked, because nobody has measured where they are on this kind of card.');
    } else if (pics.length && this.shines(c)) { row(need, 'unchecked', { item: '', fields: ['finish'], ask: ASK.finish }); flags.push('The foil pattern was not checked. Another version may have the same print on another foil.'); }
    for (const f of neither) if (f !== 'border' && f !== 'back') flags.push(`The ${name(f)} matches none of the known versions.`);
    const soft = sig.filter(k => c.facts[k.field]?.[1] === 'reported' && k.rules_out?.length).map(k => k.field); if (soft.length) flags.push(`The reference for ${soft.map(name).join(', ')} comes from collector reports, not a published checklist.`);
    if (!g('card_number') && !g('printing') && !soft.length) flags.push('The catalogue entry is incomplete, with no number or printing recorded.');
    if (this.L.PATTERN_BACK.includes(c.layout) && g('back') && !contra.length && pics.length && !seen.some(v => v.face === 'back') && !('back' in said.fields)) row(need, 'back', { item: '', fields: ['back'], ask: ASK.back });       // every card of these sets comes with more than one back, so a front alone never names the version
    const front = pics.length > 0; if (!contra.length && used.some(v => !seen.includes(v) && this.has.has(c.id + '|' + v.face))) need.set('mixed', { item: '', fields: ['artwork'], ask: 'photos of one card at a time' });
    const verdict = contra.length ? LOOKALIKE : need.size || !front ? INSUFFICIENT : flags.length || by_text ? PROBABLE : EXACT;
    if (!front && !contra.length) row(need, 'front', { item: '', fields: ['artwork'], ask: 'a photo of the front' });
    return this._row(c, verdict, strength, sig, contra, need, flags);
  }
  _held(c, v) {
    const memo = v.held ??= new Map; if (memo.has(c.id)) return memo.get(c.id); const reg = v.regs.get(c.id), ref = this.ref(c.id, 'front'), foil = this.shines(c), h = this.V.held_against(reg, ref, c.layout, foil ? ['art'] : []);
    if (foil) h.differs = Math.max(h.differs, this.V.foil_against(reg, ref)); this.helds.push(h.id); memo.set(c.id, h); return h;
  }
  _looks(c, v) {       // same, detail, covered (a finger or shine), other, weak, soft (no sharp reference fits) or hidden: what one photo of the front says
    const { differs, unseen, covered, cover } = this._held(c, v); if (differs > this.E.DIFFERS) return 'other'; if (v.soft) return 'soft';
    if (this.V.likeness(v.regs.get(c.id), this.ref(c.id, 'front'), v.blur) < this.E.ALIKE) return 'weak'; return unseen + cover > this.E.UNSEEN ? 'hidden' : differs > this.E.DETAIL ? 'detail' : covered > this.E.DETAIL ? 'covered' : 'same';
  }
  _small_print(have) { const o = this.E.PRINTING.filter(([words]) => words.some(w => have.includes(w))).map(x => x[1]); return o.length ? o : ['sharp close-ups of the small print and the edges']; }
  _printing_at(items) { return this._small_print(items.map(o => this.get(o, 'printing') ?? 'None').join(' ').toLowerCase()).join(' and '); }
  _drawn_apart(c, s, looks) {       // different Pokémon in one frame: a photo fits this picture all over, and a large part of it is not what the other one has there. Never for two versions of one Pokémon
    if (!c.who.length || !s.who.length || c.who.some(w => s.who.includes(w))) return false; const both = looks.filter(([v]) => v.regs.has(s.id)).map(([v, x]) => [x, this._looks(s, v)]);
    return both.some(([x, y]) => x === 'same' && y === 'other') && both.every(([, y]) => y === 'other');
  }
  _details(c, views) { return this.V.details(views.map(v => this._held(c, v).id), views.flatMap(v => views.map(w => +(this._distinct([v, w], c.id).length > 1))), this.E.DETAIL / 2); }       // glare and fingers move, print doesn't
  _check_front(c, pics, contra, flags, need) {       // hold every named part of the front against this item's own reference
    const seen = new Map, offs = [], { LABEL } = this.L; for (const v of pics) {
      const reg = v.regs.get(c.id), ref = this.ref(c.id, 'front'), b = this.V.border(reg, ref, c.layout, v.blur); for (const [r, x] of Object.entries(this.V.check_regions(reg, ref, c.layout, v.blur))) row(seen, r, []).push(x.state);
      if (this.get(c, 'border') && b.off !== null) offs.push(b.off); row(seen, 'border', []).push(b.seen ? 'ok' : 'hidden');
    }
    if (offs.length && Math.min(...offs) > this.E.BORDER_OFF) { contra.push({ field: 'border', text: `The photo's border is a different colour. This item has ${this._val(c, 'border')}.`, source: 'photo' }); return; }
    for (const [r, x] of seen) {
      if (x.length > 1 && new Set(x).size === 1 && (x[0] === 'extra' || x[0] === 'differs')) need.set('part', { item: '', fields: [this.L.REGION_FIELD[r] ?? 'artwork'], ask: `a sharp close-up of the ${LABEL[r]}, which doesn't match any version on file` });       // two photos agree that this part is not as it should be
      const f = this.L.REGION_FIELD[r]; if (['card_number', 'printing', 'marks'].includes(f) && !x.includes('ok') && !x.includes('faint') && (x.includes('extra') || !this._absent(c, f))) row(need, 'part', { item: '', fields: [f], ask: `a sharp close-up of the ${LABEL[r]}` });       // no photo shows this spot as it should be: print is missing, or there is some too much
      if (x.includes('extra')) flags.push(`There is print or a mark in the ${LABEL[r]} that this version should not have.`); else if (x.includes('differs')) flags.push(`The ${LABEL[r]} does not look like the reference.`);
      else if (!x.includes('ok')) flags.push(`The ${LABEL[r]} is ${x.includes('faint') ? 'too blurred to check' : 'not visible, or missing from the card'}.`);
    }
  }
  _distinct(fronts, id) { const out = [], at = []; for (const v of fronts) { const q = this.V.outline(v.photo, v.regs.get(id)); if (at.every(o => Math.max(...q.map((x, i) => Math.abs(x - o[i]))) > .01)) { out.push(v); at.push(q); } } return out; }       // the same picture twice is one piece of evidence
  _absent(c, field) { if (!this.has.has(c.id + '|front') || ['back', 'border', 'finish'].includes(field)) return false; const r = Object.keys(this.L.REGION_FIELD).filter(k => this.L.REGION_FIELD[k] === field && k in this.V.regions(c.layout, 'front')); return r.length > 0 && r.every(k => c.blank.includes(k)); }
  _differs(f, a, b) { return a === null || b === null ? a !== b : f === 'card_number' ? norm_number(a) !== norm_number(b) : a !== b; }
  _val(c, f) { const x = this.get(c, f); return f === 'card_number' && x === NO_NUMBER ? 'no printed number' : !x ? `a ${name(f)} the catalogue has no record of` : f === 'back' ? `a ${x} back` : f === 'border' ? `a ${x} border` : f === 'card_number' ? `number ${x}` : x; }
  _row(c, verdict, strength, signals, contradictions, need, flags = []) { return { id: c.id, title: c.title, family: c.family, verdict, strength, signals, contradictions, flags, unresolved: Object.fromEntries(need), ask: [...need.values()].find(n => n.ask)?.ask ?? null }; }
  _outcome(cands, photos, used) {
    const top = cands[0]?.verdict, mixed = cands.filter(c => 'mixed' in c.unresolved), open = cands.filter(c => c.verdict === INSUFFICIENT);
    const whole = used.length > 0 && open.some(c => !('mixed' in c.unresolved) && !('unlike' in c.unresolved) && used.every(v => v.regs.has(c.id)));       // one item explains every photo
    if (top !== EXACT && top !== PROBABLE && !whole && mixed.length) return { verdict: INSUFFICIENT, id: null, options: mixed.map(c => c.id), text: 'These photos show more than one card or item. Search one at a time.' };
    if (top === EXACT || top === PROBABLE) return { verdict: top, id: cands[0].id, text: cands[0].title };
    if (open.length) { const ask = open.find(c => c.ask)?.ask; return { verdict: INSUFFICIENT, id: null, options: open.map(c => c.id), text: `Could be ${open.length} different item${open.length > 1 ? 's' : ''}. ` + (ask ? `Add ${ask} to settle it.` : 'A clear photo is needed.') }; }
    if (cands.length) return { verdict: LOOKALIKE, id: null, text: 'Close, but every known version is contradicted. This may be a version that is not in the catalogue.' };
    return { verdict: INSUFFICIENT, id: null, options: [], text: used.length || !photos.length ? 'Nothing in the catalogue matches.' : 'The photo could not be matched to any reference.' };
  }
  _copy(shifts) {       // traits of this one copy, kept apart from which card it is
    const known = shifts.map(s => s.filter(x => x !== null).map(Math.abs)), m = Math.max(0, ...known.flat()), full = known.some(k => k.length === 2), far = s => Math.max(...s.map(x => Math.abs(x || 0)));
    return { cut: m > .055 ? 'miscut' : !full ? 'not measurable' : m > .025 ? 'off-centre' : 'normal', shift: shifts.length ? shifts.reduce((a, s) => far(s) > far(a) ? s : a) : null };
  }

  // ---- is this listing the one I want? ----
  async check_listing(target, title, photos, want = []) {
    const res = await this.identify(photos, title), t = this.items.get(target); let r = res.candidates.find(x => x.id === target);
    if (!r) { const shown = res.outcome.id; r = this._row(t, UNRELATED, 0, [], [], new Map); r.flags.push(shown ? `The photo looks like ${this.items.get(shown).title}.` : 'Nothing in this listing matches the item you want.'); }
    for (const w of want) { const { cut } = res.copy; if (w !== 'miscut' || r.verdict === LOOKALIKE || r.verdict === UNRELATED) continue;
      if (cut === 'miscut') r.signals.push({ field: 'cut', text: 'The print is shifted past the border, so this copy is miscut.', source: 'photo' });
      else if (cut === 'normal' || cut === 'off-centre') { r.verdict = LOOKALIKE; r.contradictions.push({ field: 'cut', text: `You want a miscut. This copy's cut looks ${cut}.`, source: 'photo' }); }
      else { r.verdict = INSUFFICIENT; r.unresolved.cut = { item: '', fields: ['cut'], ask: 'a photo with all four edges in view' }; r.ask ??= 'a photo with all four edges in view'; } }
    if (res.said.traits.includes('miscut') && res.copy.cut === 'normal') r.flags.push('The title says miscut, but the photo shows a normal cut.'); return { ...r, copy: res.copy, photos: res.photos };
  }
}
// Without the text reader a printed number is never read, so the phone stops at "probable"
export const UNREAD = 'The phone version does not read the printed number, so compare it with the card yourself.';
export function cap(r) { for (const x of [r, r.outcome, ...(r.candidates || [])]) if (x?.verdict === EXACT) { x.verdict = PROBABLE; x.flags?.push(UNREAD); } return r; }
