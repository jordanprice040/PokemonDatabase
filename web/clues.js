// Turns the lines read from a photo into clues (Pokémon, numbers, words, years), and lists the catalogue entries that share most of them.
// It only suggests. Nothing here can tell that a photo shows an exact version. No page code, so tests/clues_test.js can run it on its own.
const Clues = (() => {
  const C = typeof Core === 'undefined' ? require('./core.js') : Core, { norm } = C, kana = /[\u30a1-\u30fa]/, tight = s => norm(s).replace(/[\s・·.,:：;!！?？'"「」()（）\[\]_*]+/g, ''), latin = s => norm(s).replace(/[^a-z0-9]+/g, '')
  // Brand names as they are printed, and the word the catalogue uses for them.
  const BRANDS = Object.entries({ ニッスイ: 'nissui', トップサン: 'topsun', バンダイ: 'bandai', カードダス: 'carddass', 丸美屋: 'marumiya', アマダ: 'amada', 天田: 'amada', 明治: 'meiji', 永谷園: 'nagatanien', ロッテ: 'lotte', 第一パン: 'daiichi', シールダス: 'sealdass', トミー: 'tomy', タカラトミー: 'takara', てれびくん: 'televi', バンプレスト: 'banpresto', バトリオ: 'battrio', トレッタ: 'tretta', メザスタ: 'mezastar', ガオーレ: 'gaole', メンコ: 'menko', フルタ: 'furuta', 小学館: 'shogakukan', スクラップ: 'scrap', セイカ: 'seika', キッズ: 'kids' }).map(([k, v]) => [tight(k), v])
  const PLAIN = new Set('pokemon pocket monsters pocketmonsters monster nintendo creatures creature game freak gamefreak inc tokyo shopro sho pro kikaku the and of for to with from your this that card cards japan made no not hp lv ex type basic stage damage energy attack weakness resistance retreat cost illus during turn'.split(' '))

  // Is name somewhere in text, with at most `slips` letters wrong? Gives the number of wrong letters, or null.
  function near(text, name, slips) {
    if (text.includes(name)) return 0; if (!slips || text.length < name.length - slips) return null
    let row = Array.from({ length: name.length + 1 }, (_, i) => i), best = name.length
    for (const c of text) { const next = [0]; for (let j = 1; j <= name.length; j++) next[j] = Math.min(row[j - 1] + (name[j - 1] !== c), row[j] + 1, next[j - 1] + 1); row = next; if (row[name.length] < best) best = row[name.length] }
    return best <= slips ? best : null
  }
  const named = new WeakMap, spellings = (en, ja) => { let v = named.get(en); if (!v) named.set(en, v = en.map((x, i) => ({ dex: i + 1, en: latin(x), ja: tight(ja[i]), long: [...(ja[i] || '')].length }))); return v }

  // lines: [{ text, sure, h }]. names and names_ja: the Pokémon in Pokédex order.
  function read(lines, names, names_ja) {
    const tall = Math.max(1, ...lines.map(l => l.h || 1)), poke = new Map, numbers = new Map, words = new Map, all = spellings(names, names_ja); let year = 0, japanese = false, english = 0
    const add = (m, k, v) => { if (!(m.get(k) >= v)) m.set(k, v) }
    for (const { text, h = tall, sure = 1 } of lines) {
      const t = tight(text), l = latin(text), big = .5 + .5 * Math.min(1, h / tall * 1.5), aside = /evolves|進化|から進/i.test(text), back = [...text].reverse().join(''), r = kana.test(text) ? tight(back) : '', hits = []; if (kana.test(text) || /[ぁ-ゖ]{2}/.test(text)) japanese = true
      const parts = norm(text).split(/[^a-z0-9]+/).filter(Boolean); english += parts.filter(w => /^[a-z]{4,}$/.test(w)).length
      for (const p of all) {
        let off = null
        if (p.ja && t.length >= p.ja.length - 1) { const n = p.long; off = n < 3 ? t === p.ja ? 0 : null : near(t, p.ja, n > 4 ? 1 : 0) ?? (r && n > 3 ? near(r, p.ja, 0) : null); if (off !== null) { hits.push([p, off, p.ja]); continue } }
        if (p.en.length < 5 ? parts.includes(p.en) : l.includes(p.en)) hits.push([p, 0, p.en]); else if (p.en.length > 6 && parts.some(w => Math.abs(w.length - p.en.length) < 2 && near(w, p.en, 1) !== null)) hits.push([p, 1, p.en])
      }
      const clean = hits.some(x => !x[1]), sound = hits.filter(x => !(clean && x[1]))      // a name read without a slip rules out the ones that only nearly fit, and a longer name the shorter one inside it
      for (const [p, off, s] of sound) if (!sound.some(([q, , z]) => q !== p && z.length > s.length && z.includes(s))) add(poke, p.dex, (off ? .7 : 1) * big * (aside ? .3 : 1) * Math.min(1, sure + .1))
      const flat = text.normalize('NFKC')
      for (const m of flat.matchAll(/(?:^|[^\w/])([A-Za-z]{0,3}\d{1,3})\s*[/／]\s*([A-Za-z]{0,3}\d{1,3}|[A-Za-z0-9]{1,4}-P)(?![\w/])/g)) add(numbers, m[1] + '/' + m[2], 3)
      for (const m of flat.matchAll(/\bN[oO0][.:。\s]*0*(\d{1,4})/g)) add(numbers, m[1], 2)
      if (/^[\s\x21-\x2f:]*\d{1,4}[\s\x21-\x2f:]*$/.test(flat)) { const v = flat.replace(/\D/g, ''); if (!/^(19|20)\d\d$/.test(v)) add(numbers, v.replace(/^0+(?=\d)/, ''), /^0\d\d$/.test(v) ? 2 : 1) }
      for (const m of flat.matchAll(/\b([A-Z]{1,5}-?\d{1,3})\b/g)) if (!/^(HP|LV|TM)/.test(m[1])) add(numbers, m[1], 2)
      for (const m of flat.matchAll(/(?:^|\D)(199\d|20[0-4]\d)(?!\d)/g)) year = Math.max(year, +m[1])
      for (const w of parts) if (w.length > 2 && !PLAIN.has(w) && !/^\d+$/.test(w)) add(words, w, sure)
      for (const [k, w] of BRANDS) if (t.includes(k)) add(words, w, 1)
      if (/[^\x00-\u024f]{4,}/.test(t) && t.length < 24 && !sound.length) add(words, t, sure)      // a Japanese title, looked for as it stands
    }
    return { poke, numbers, words, year, lang: japanese ? 'Japanese' : english > 3 ? 'English' : '' }
  }

  let kept = {}
  function index(items) {      // how rare each word is among the entries, so "topsun" counts for more than "holo"
    if (kept.items === items) return kept; const df = new Map; for (const i of items) for (const w of new Set(i.w.split(' '))) if (w) df.set(w, (df.get(w) || 0) + 1)
    return kept = { items, df, top: Math.log(items.length + 1) }
  }
  const plain = s => norm(s).replace(/\s+/g, '').replace(/(^|[^0-9])0+(?=\d)/g, '$1')
  // The best entries first, as [{ item, score, same }]. same: what the photo and the entry have in common, in words.
  function rank(items, c, most = 60) {
    const { df, top } = index(items), nums = [...c.numbers].map(([v, w]) => [plain(v), w, v]), full = nums.filter(x => x[0].includes('/')), halves = new Map(full.map(x => [x[0].split('/')[0], x])), out = []
    const least = c.poke.size ? 2.4 : 1.5, words = [...c.words].map(([w, s]) => /^[\x00-\x7f]+$/.test(w) ? [w, df.has(w) ? s * (1 - Math.log(df.get(w)) / top) : 0, ` ${w} `] : [w, s * .8, null]).filter(x => x[1] > 0)
    for (const it of items) {
      let score = 0, name = 0, no = 0; const same = []
      for (const d of it.dex) { const p = c.poke.get(d); if (p > name) name = p } if (name) { score += 5 * name / Math.sqrt(Math.min(4, it.dex.length)); same.push('name') }
      if (it.number && nums.length) {
        const n = plain(it.number); for (const [v, w] of nums) if (v === n) no = Math.max(no, w === 3 ? 6 : w === 2 ? 2.5 : 1.2); if (!no && halves.has(n.split('/')[0])) no = n.includes('/') ? .6 : 1.5
        if (no) { score += no; if (no > 1) same.push('number') }
      }
      if (!name && !no && !words.length) continue
      for (const [v, w] of nums) if (w < 3 && it.dex.includes(+v)) { score += w === 2 ? 2 : .5; if (w === 2 && no <= 1) same.push('Pokédex number'); break }
      let said = 0; for (const [w, s, whole] of words) if (whole ? it.w.includes(whole) : it.k.includes(w)) said += 3 * s; if (said) { score += Math.min(6, said); same.push('wording') }
      if (score < least) continue
      if (c.year && it.year) { const d = it.year - c.year; score += d === 0 ? .8 : d === 1 ? .5 : d < 0 ? -1 : d > 4 ? -.3 : 0 }
      if (c.lang && it.lang) score += it.lang.includes(c.lang) ? .5 : -1
      out.push({ item: it, score, same })
    }
    return out.sort((a, b) => b.score - a.score).slice(0, most)
  }
  return { read, rank }
})()
if (typeof module !== 'undefined') module.exports = Clues
