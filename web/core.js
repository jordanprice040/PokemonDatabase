// Search, sorting and binder layout. No page code here, so tests/core_test.js can run it on its own.
const Core = (() => {
  const norm = s => String(s ?? '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
  const collate = new Intl.Collator('en', { numeric: true, sensitivity: 'base' })
  const REGIONS = [[151, 'Kanto'], [251, 'Johto'], [386, 'Hoenn'], [493, 'Sinnoh'], [649, 'Unova'], [721, 'Kalos'], [809, 'Alola'], [905, 'Galar and Hisui'], [1025, 'Paldea']]
  const region = d => REGIONS.find(r => d <= r[0])?.[1] ?? 'Newer Pokémon'

  // Rows from /api/catalog become items. The Pokémon's Japanese names are searchable too.
  function unpack(c) {
    return c.items.map(([id, title, s, pic, dex, kind, line, year, number, lang]) => {
      const set = c.sets[s], k = norm([title, set.name, set.maker, ...dex.map(d => c.names[d - 1] + ' ' + c.names_ja[d - 1])].join(' '))
      return { id, title, s, pic, dex, kind: c.kinds[kind], line: c.lines[line], year, number, lang: c.languages[lang], set: set.name, poke: dex.length ? c.names[dex[0] - 1] : null, k, w: words(k) }
    })
  }
  const words = k => k.split(/[^a-z0-9]+/).filter(Boolean).map(x => x.replace(/^0+(?=\d)/, ''))

  // "#25" is a Pokédex number. A bare "25" is any number on the item, or the Pokédex number, with the first ranked higher.
  function rank(it, tokens) {
    let score = 0
    for (const t of tokens) {
      if (/^#\d+$/.test(t)) { if (!it.dex.includes(+t.slice(1))) return -1; score += 3; continue }
      const n = /^\d+$/.test(t) ? t.replace(/^0+(?=\d)/, '') : null, whole = it.w.includes(n ?? t)
      if (n) { if (whole) score += norm(it.number) === t || norm(it.number) === n ? 4 : 2; else if (it.dex.includes(+n)) score += 1; else return -1 }
      else if (whole) score += 2
      else if (!it.k.includes(t)) return -1
    }
    return score
  }
  const tokens = q => norm(q).split(/\s+/).filter(Boolean)
  const sameNumber = (a, b) => { const f = x => norm(x).replace(/\s+/g, '').replace(/(^|[^0-9])0+(?=\d)/g, '$1'); return f(a) === f(b) || f(a).split('/')[0] === f(b) }

  // has(item) -> 'owned' | 'wanted' | ''
  function filter(items, f, has = () => '') {
    const t = tokens(f.q), out = []
    for (const it of items) {
      if (f.dex && !it.dex.includes(+f.dex)) continue
      if (f.dex_from && !it.dex.some(d => d >= +f.dex_from && d <= +(f.dex_to || f.dex_from))) continue
      if (f.kind && it.kind !== f.kind || f.line && it.line !== f.line || f.set && it.set !== f.set || f.lang && it.lang !== f.lang) continue
      if (f.year_from && !(it.year >= +f.year_from) || f.year_to && !(it.year && it.year <= +f.year_to)) continue
      if (f.number && !(it.number && sameNumber(it.number, f.number))) continue
      if (f.mine) { const h = has(it); if (f.mine === 'neither' ? h : f.mine === 'missing' ? h === 'owned' : h !== f.mine) continue }
      const r = rank(it, t); if (r >= 0) out.push([it, r])
    }
    return out
  }

  const KEY = { dex: i => i.dex[0] ?? null, pokemon: i => i.poke, name: i => i.title, number: i => i.number, year: i => i.year, kind: i => i.kind, line: i => i.line, set: i => i.set, added: i => i.added ?? null, priority: i => i.priority ?? null }
  const cmp = (a, b) => typeof a === 'number' && typeof b === 'number' ? a - b : collate.compare(a, b)
  // Unknown values go last whichever way the order runs. Ties fall back to Pokédex number, set, item number, then name.
  function sort(items, by, desc = false) {
    const one = (k, dir) => (a, b) => { const x = KEY[k](a), y = KEY[k](b); return x == null ? (y == null ? 0 : 1) : y == null ? -1 : dir * cmp(x, y) }
    const chain = [one(by, desc ? -1 : 1), ...['dex', 'set', 'number', 'name'].filter(k => k !== by).map(k => one(k, 1))]
    return [...items].sort((a, b) => { for (const c of chain) { const r = c(a, b); if (r) return r } return 0 })
  }
  function search(items, f, has) {
    const hits = filter(items, f, has)
    if (f.sort && f.sort !== 'best') return sort(hits.map(h => h[0]), f.sort, f.desc)
    if (!tokens(f.q).length) return hits.map(h => h[0])
    return hits.map((h, i) => [...h, i]).sort((a, b) => b[1] - a[1] || a[2] - b[2]).map(h => h[0])
  }

  const GROUP = { dex: i => i.dex.length ? region(i.dex[0]) : 'No Pokémon named', pokemon: i => i.poke ? norm(i.poke)[0].toUpperCase() : 'No Pokémon named', name: i => norm(i.title)[0].toUpperCase(), year: i => i.year ? String(i.year) : 'Year unknown', kind: i => i.kind, set: i => i.set }

  // The pockets of a binder: items, or null for an empty pocket. mine and wanted are lists of items.
  // Filled automatically, everything that fits the rule goes in. Filled by hand, only what was placed. "hand" order keeps the saved pockets.
  function layout(b, mine, wanted) {
    const own = new Map(mine.map(i => [i.id, i])), want = new Map((b.wanted ? wanted : []).filter(i => !own.has(i.id)).map(i => [i.id, { ...i, ghost: true }]))
    const at = id => own.get(id) || want.get(id) || null, placed = (b.slots || []).map(id => id && at(id))
    const pool = b.fill === 'auto' ? filter([...own.values(), ...want.values()], b.rule || {}).map(x => x[0]) : placed.filter(Boolean)
    if (b.sort === 'hand') {
      const ok = new Set(pool.map(i => i.id)), out = placed.map(i => i && ok.has(i.id) ? i : null), there = new Set(out.filter(Boolean).map(i => i.id))
      for (const i of pool) if (!there.has(i.id)) out.push(i)                     // newly added items go to the back, so nothing arranged by hand moves
      while (out.length && !out[out.length - 1]) out.pop()
      return out
    }
    const s = sort(pool, b.sort, b.desc), g = b.breaks && GROUP[b.sort]
    if (!g) return s
    const out = []; let last
    for (const i of s) { const k = g(i); if (last !== undefined && k !== last) while (out.length % b.pockets) out.push(null); out.push(i); last = k }
    return out
  }
  const label = (b, page) => { const g = GROUP[b.sort], i = page.filter(Boolean); if (!g || !i.length) return ''; const a = g(i[0]), z = g(i[i.length - 1]); return a === z ? a : `${a} to ${z}` }

  // Where a hand-made move lands: the two pockets swap.
  function swap(slots, a, b) { const s = [...slots]; while (s.length <= Math.max(a, b)) s.push(null); [s[a], s[b]] = [s[b], s[a]]; while (s.length && !s[s.length - 1]) s.pop(); return s }

  return { norm, unpack, search, filter, sort, layout, label, swap, region }
})()
if (typeof module !== 'undefined') module.exports = Core
