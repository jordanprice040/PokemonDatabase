// Search, sorting and binder layout. No page code here, so tests/core_test.js can run it on its own.
const Core = (() => {
  const norm = s => String(s ?? '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
  const collate = new Intl.Collator('en', { numeric: true, sensitivity: 'base' })
  const REGIONS = [[151, 'Kanto'], [251, 'Johto'], [386, 'Hoenn'], [493, 'Sinnoh'], [649, 'Unova'], [721, 'Kalos'], [809, 'Alola'], [905, 'Galar and Hisui'], [1025, 'Paldea']]
  const region = d => REGIONS.find(r => d <= r[0])?.[1] ?? 'Newer Pokémon'

  // Rows from /api/catalog become items. The Pokémon's Japanese names are searchable too.
  function unpack(c) {
    const said = new Map, once = s => { let v = said.get(s); if (v === undefined) said.set(s, v = norm(s)); return v }        // thousands of entries share a set and a Pokémon
    return c.items.map(([id, title, s, pic, dex, kind, line, year, number, lang, bulba, more]) => {
      const set = c.sets[s]
      return make({ id, title, s, pic, dex, kind: c.kinds[kind], line: c.lines[line], year, number, lang: c.languages[lang], set: set.name, bulba, more: c.details?.[more] }, c, set.maker, once)
    })
  }
  function make(i, c, maker = '', once = norm) {
    const k = [norm(i.title), once(i.set || ''), once(maker), ...i.dex.map(d => once(c.names[d - 1] + ' ' + c.names_ja[d - 1]))].join(' ')
    return { ...i, line: i.line || null, set: i.set || null, year: i.year || null, number: i.number || null, poke: i.dex.length ? c.names[i.dex[0] - 1] : null, k, w: ` ${words(k).join(' ')} ` }
  }
  const words = k => k.split(/[^a-z0-9]+/).filter(Boolean).map(x => x.replace(/^0+(?=\d)/, ''))

  // "#25" is a Pokédex number. A bare "25" is any number on the item, or the Pokédex number, with the first ranked higher.
  function rank(it, tokens) {
    let score = 0
    for (const t of tokens) {
      if (/^#\d+$/.test(t)) { if (!it.dex.includes(+t.slice(1))) return -1; score += 3; continue }
      const n = /^\d+$/.test(t) ? t.replace(/^0+(?=\d)/, '') : null, whole = it.w.includes(` ${n ?? t} `)
      if (n) { if (whole) score += norm(it.number) === t || norm(it.number) === n ? 4 : 2; else if (it.dex.includes(+n)) score += 1; else return -1 }
      else if (whole) score += 2
      else if (!it.k.includes(t)) return -1
    }
    return score
  }
  const tokens = q => norm(q).split(/\s+/).filter(Boolean)
  const sameNumber = (a, b) => { const f = x => norm(x).replace(/\s+/g, '').replace(/(^|[^0-9])0+(?=\d)/g, '$1'); return f(a) === f(b) || f(a).split('/')[0] === f(b) }

  const spare = i => Math.max(0, (+i.qty || 1) - (+i.keep || 1))       // copies beyond the ones the owner means to keep
  const TCG = 'TCG cards'
  const some = v => [].concat(v || []).filter(Boolean)
  // has(item) -> 'owned' | 'wanted' | ''. kind, line, set, lang and dex take one value or a list of them.
  function filter(items, f, has = () => '') {
    const t = tokens(f.q), out = [], one = ['kind', 'line', 'set', 'lang'].map(k => [k, some(f[k])]).filter(x => x[1].length), dex = some(f.dex).map(Number)
    for (const it of items) {
      if (dex.length && !it.dex.some(d => dex.includes(d)) || f.spare && !spare(it)) continue
      if (f.dex_from && !it.dex.some(d => d >= +f.dex_from && d <= +(f.dex_to || f.dex_from))) continue
      if (one.some(([k, v]) => !v.includes(it[k]))) continue
      if (f.year_from && !(it.year >= +f.year_from) || f.year_to && !(it.year && it.year <= +f.year_to)) continue
      if (f.scope && (f.scope === 'tcg') !== (it.kind === TCG)) continue
      if (f.bulba && (f.bulba === 'only') !== (it.bulba === 2)) continue
      if (f.number && !(it.number && sameNumber(it.number, f.number))) continue
      if (f.mine) { const h = has(it); if (f.mine === 'own' ? !it.own : f.mine === 'neither' ? h : f.mine === 'missing' ? h === 'owned' : h !== f.mine) continue }
      const r = rank(it, t); if (r >= 0) out.push([it, r])
    }
    return out
  }

  const KEY = { dex: i => i.dex[0] ?? null, pokemon: i => i.poke, name: i => i.title, number: i => i.number, year: i => i.year, kind: i => i.kind, line: i => i.line, set: i => i.set, added: i => i.added ?? null, priority: i => i.priority ?? null }
  const cmp = (a, b) => typeof a === 'number' && typeof b === 'number' ? a - b : collate.compare(a, b)
  // Unknown values go last whichever way the order runs. Ties fall back to Pokédex number, set, item number, then name.
  function sort(items, by, desc = false) {
    // Comparing text is slow, so each different value is put in order once and then compared by its place.
    const place = {}, at = k => place[k] ||= (() => { const vs = [...new Set(items.map(KEY[k]))].filter(v => v != null).sort(cmp), m = new Map; let r = 0; vs.forEach((v, i) => m.set(v, i && cmp(vs[i - 1], v) ? ++r : r)); return m })()
    const big = items.length > 500, val = (k, i) => { const v = KEY[k](i); return v == null || !big || typeof v === 'number' ? v : at(k).get(v) }
    const one = (k, dir) => (a, b) => { const x = val(k, a), y = val(k, b); return x == null ? (y == null ? 0 : 1) : y == null ? -1 : dir * cmp(x, y) }
    const chain = [one(by, desc ? -1 : 1), ...(by === 'set' ? ['number', 'dex', 'name'] : ['dex', 'set', 'number', 'name']).filter(k => k !== by).map(k => one(k, 1))]
    return [...items].sort((a, b) => { for (const c of chain) { const r = c(a, b); if (r) return r } return 0 })
  }
  function search(items, f, has) {
    const hits = filter(items, f, has)
    if (f.sort && f.sort !== 'best') return sort(hits.map(h => h[0]), f.sort, f.desc)
    if (!tokens(f.q).length) return hits.map(h => h[0])
    return hits.map((h, i) => [...h, i]).sort((a, b) => b[1] - a[1] || a[2] - b[2]).map(h => h[0])
  }

  const GROUP = { dex: i => i.dex.length ? region(i.dex[0]) : 'No Pokémon named', pokemon: i => i.poke ? norm(i.poke)[0].toUpperCase() : 'No Pokémon named', name: i => norm(i.title)[0].toUpperCase(), year: i => i.year ? String(i.year) : 'Year unknown', kind: i => i.kind, set: i => i.set || 'No set' }

  // The pockets of a binder: items, or null for an empty pocket. mine and wanted are lists of items.
  // Filled automatically, everything that fits the rule goes in. Filled by hand, only what was placed. "hand" order keeps the saved pockets.
  // missing also shows catalogue entries (all) that fit and aren't owned. "dex" gives every Pokémon one pocket.
  const narrow = r => ['kind', 'line', 'set', 'dex', 'q', 'lang', 'dex_from', 'year_from', 'year_to'].some(k => some(r?.[k]).length)
  function layout(b, mine, wanted, all = [], names = []) {
    if (b.fill === 'dex') return everyone(b, mine, wanted, names)
    const own = new Map(mine.map(i => [i.id, i])), want = new Map((b.wanted ? wanted : []).filter(i => !own.has(i.id)).map(i => [i.id, { ...i, ghost: true }]))
    if (b.missing && b.fill === 'auto' && narrow(b.rule) && !b.rule.spare) for (const [i] of filter(all, b.rule)) if (!own.has(i.id) && !want.has(i.id)) want.set(i.id, { ...i, ghost: true, gap: true })
    const at = id => own.get(id) || want.get(id) || null, placed = (b.slots || []).map(id => id && at(id))
    const pool = b.fill === 'auto' ? filter([...own.values(), ...want.values()], b.rule || {}).map(x => x[0]) : placed.filter(Boolean)
    if (b.sort === 'hand') {
      const ok = new Set(pool.map(i => i.id)), out = placed.map(i => i && ok.has(i.id) ? i : null), there = new Set(out.filter(Boolean).map(i => i.id))
      for (const i of pool) if (!there.has(i.id)) out.push(i)                     // newly added items go to the back, so nothing arranged by hand moves
      while (out.length && !out[out.length - 1]) out.pop()
      return out
    }
    return paged(sort(pool, b.sort, b.desc), b, b.breaks && GROUP[b.sort])
  }
  // One pocket for each Pokémon, in Pokédex order. An item fills one pocket only, and one that shows a single Pokémon is used before a group picture.
  function everyone(b, mine, wanted, names) {
    const r = b.rule || {}, { dex, dex_from, dex_to, ...rest } = r, only = some(dex).map(Number), fits = its => filter(its, rest).map(x => x[0]).sort((a, z) => a.dex.length - z.dex.length || cmp(a.added || '', z.added || ''))
    const slots = names.map((_, k) => k + 1).filter(d => (!only.length || only.includes(d)) && d >= (+dex_from || 1) && d <= (+dex_to || Infinity)), got = new Map, used = new Set
    const own = fits(mine), take = (d, i) => { got.set(d, i); used.add(i.id) }
    for (const d of slots) { const i = own.find(i => i.id === b.picks?.[d] && i.dex.includes(d)); if (i && !used.has(i.id)) take(d, i) }
    const open = new Set(slots), fill = its => { for (const i of its) if (!used.has(i.id)) { const d = i.dex.find(d => open.has(d) && !got.has(d)); if (d) take(d, i) } }
    fill(own); if (b.wanted) fill(fits(wanted).filter(i => !own.some(o => o.id === i.id)).map(i => ({ ...i, ghost: true })))
    return paged(slots.map(d => ({ ...(got.get(d) || { id: null, title: names[d - 1], poke: names[d - 1], dex: [d], kind: 'Other items', ghost: true, gap: true }), slot: d })), b, b.breaks && (i => region(i.slot)))
  }
  function paged(s, b, g) {
    if (!g) return s
    const out = []; let last
    for (const i of s) { const k = g(i); if (last !== undefined && k !== last) while (out.length % b.pockets) out.push(null); out.push(i); last = k }
    return out
  }
  const label = (b, page) => { const g = b.fill === 'dex' ? i => region(i.slot) : GROUP[b.sort], i = page.filter(Boolean); if (!g || !i.length) return ''; const a = g(i[0]), z = g(i[i.length - 1]); return a === z ? a : `${a} to ${z}` }

  // Where a hand-made move lands: the two pockets swap.
  function swap(slots, a, b) { const s = [...slots]; while (s.length <= Math.max(a, b)) s.push(null); [s[a], s[b]] = [s[b], s[a]]; while (s.length && !s[s.length - 1]) s.pop(); return s }

  // ---- importing a list ---------------------------------------------------------------------
  // Comma, semicolon or tab separated text, with quoted cells.
  function parse(text) {
    text = text.replace(/^\uFEFF/, ''); const first = text.split(/\r?\n/).find(l => l.trim()) || '', bare = first.replace(/"[^"]*"/g, ''), sep = ['\t', ';', ','].map(s => [s, bare.split(s).length]).sort((a, b) => b[1] - a[1])[0]
    if (sep[1] < 2 || !/[\t;"]/.test(text) && !columns([first.split(',')]).head) return text.split(/\r?\n/).map(l => [l.trim()]).filter(r => r[0])       // a plain list, one item a line
    const rows = []; let row = [], cell = '', q = false
    for (let i = 0; i < text.length; i++) {
      const c = text[i]
      if (q) { if (c !== '"') cell += c; else if (text[i + 1] === '"') { cell += c; i++ } else q = false }
      else if (c === '"' && !cell.trim()) { q = true; cell = '' } else if (c === sep[0]) { row.push(cell.trim()); cell = '' } else if (c === '\n') { row.push(cell.trim()); rows.push(row); row = []; cell = '' } else if (c !== '\r') cell += c
    }
    row.push(cell.trim()); rows.push(row); return rows.filter(r => r.some(Boolean))
  }
  const FIELDS = {
    name: 'Item name', pokemon: 'Pokémon', dex: 'Pokédex number', set: 'Set', number: 'Item number', kind: 'Product type', line: 'Brand or line', year: 'Year', lang: 'Language', qty: 'Copies', condition: 'Condition', paid: 'Price paid', currency: 'Currency', acquired: 'Date you got it', note: 'Notes', list: 'Have or want', most: 'Most you’d pay', id: 'Catalogue id'
  }
  const HEADS = {
    name: 'item name,name,item,title,card,card name,product,description', pokemon: 'pokemon,character,species,pokemon name', dex: 'dex,pokedex,pokedex number,dex number,dex no,national dex,pokedex no', set: 'set,set name,series,expansion', number: 'number,no,item number,card number,card no,item no,#', kind: 'type,product type,category,kind', line: 'brand,maker,line,manufacturer,brand or line,company',
    year: 'year,release year,released,year of release', lang: 'language,lang', qty: 'copies,qty,quantity,count,amount,how many', condition: 'condition,grade,cond', paid: 'paid,price paid,price,cost,purchase price,paid in total,bought for', currency: 'currency', acquired: 'date you got it,date,acquired,date acquired,purchase date,date bought,bought', note: 'notes,note,comments,comment', list: 'have or want,status,list,owned', most: 'most youd pay,max price,target price,budget', id: 'catalogue id,catalog id,id'
  }
  const headOf = new Map(Object.entries(HEADS).flatMap(([f, l]) => l.split(',').map(x => [x, f])))
  // What each column means, from its heading. Without headings, the first column is the item name.
  function columns(rows) {
    const used = new Set(), map = (rows[0] || []).map(h => { const f = headOf.get(norm(h).replace(/[^a-z0-9# ]+/g, '').replace(/\s+/g, ' ').trim()); if (!f || used.has(f)) return ''; used.add(f); return f }), head = map.some(f => ['name', 'pokemon', 'dex', 'number', 'id', 'set'].includes(f))
    return { head, map: head ? map : (rows[0] || []).map((_, i) => i ? '' : 'name') }
  }
  const iso = (y, m, d) => { const x = new Date(Date.UTC(y, m - 1, d)); return x.getUTCMonth() === m - 1 && x.getUTCDate() === d && y > 1990 ? x.toISOString().slice(0, 10) : null }
  // dayFirst comes from the whole column: one "25/12" settles how the others are read.
  function day(s, dayFirst, today) {
    let m, r = null
    if (m = s.match(/^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[T ].*)?$/)) r = iso(+m[1], +m[2], +m[3]); else if (m = s.match(/^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})$/)) r = iso(m[3].length === 2 ? 2000 + +m[3] : +m[3], +m[dayFirst ? 2 : 1], +m[dayFirst ? 1 : 2])
    else if (/^\d{5}(\.\d+)?$/.test(s)) r = new Date(Math.floor(+s) * 864e5 - 2209161600000).toISOString().slice(0, 10)            // how spreadsheets store a date
    return r && (!today || r <= today) ? r : null
  }
  function price(s) {
    const cur = /¥|￥|円|jpy/i.test(s) ? 'JPY' : /€|eur/i.test(s) ? 'EUR' : /£|gbp/i.test(s) ? 'GBP' : /\$|usd/i.test(s) ? 'USD' : null; let t = s.replace(/[^\d.,-]/g, '')
    t = /^\d+,\d{2}$/.test(t) || /^\d{1,3}(\.\d{3})+,\d+$/.test(t) ? t.replace(/\./g, '').replace(',', '.') : t.replace(/,/g, ''); return /^\d+(\.\d+)?$/.test(t) ? [+t, cur] : null
  }
  // Rows become records. A value that can't be read is kept in the notes and reported, never dropped or guessed.
  function records(rows, map, o = {}) {
    const at = f => map.indexOf(f), get = (r, f) => at(f) < 0 ? '' : String(r[at(f)] ?? '').trim(), dayFirst = rows.some(r => +(get(r, 'acquired').match(/^(\d{1,2})[-/.]\d{1,2}[-/.]/)?.[1] || 0) > 12)
    return rows.map(r => {
      const x = {}, bad = []; for (const f of ['id', 'name', 'pokemon', 'dex', 'set', 'number', 'kind', 'line', 'year', 'lang', 'condition']) x[f] = get(r, f)
      const miss = (f, v) => { bad.push(`${FIELDS[f]}: ${v}`); return null }, num = v => /^\d+(\.0+)?$/.test(v) ? Math.trunc(+v) : null; let v
      x.qty = (v = get(r, 'qty')) ? num(v) || miss('qty', v) : null; x.acquired = (v = get(r, 'acquired')) ? day(v, dayFirst, o.today) || miss('acquired', v) : null; if (x.year) { const y = x.year.match(/\b(19|20)\d\d\b/); x.year = y ? +y[0] : miss('year', x.year) } else x.year = null
      const cur = (v = get(r, 'currency')) ? price('0' + v)?.[1] || miss('currency', v) : null
      for (const f of ['paid', 'most']) { v = get(r, f); const p = v && price(v); x[f] = v ? p ? p[0] : miss(f, v) : null; if (p && (p[1] || cur)) x.currency = p[1] || cur }
      const l = norm(get(r, 'list')); x.list = /^(want|wish|missing|need|no$|false$)/.test(l) ? 'wanted' : /^(have|own|got|yes$|true$|collection|x$)/.test(l) ? 'owned' : (l && miss('list', get(r, 'list')), o.list || 'owned')
      x.note = [get(r, 'note'), ...bad].filter(Boolean).join('\n'); x.bad = bad; x.text = [x.name, x.pokemon, x.set, x.number && 'No. ' + x.number, x.year].filter(Boolean).join(', ') || x.id || 'Empty row'; return x
    })
  }
  const SKIP = new Set('pokemon card cards the a an of and for with item no number'.split(' ')), stem = t => t.length > 3 ? t.replace(/s$/, '') : t
  // Finds each record in the catalogue. "sure" only when one entry holds every word and nothing contradicts it.
  function matcher(items, names) {
    const post = new Map, byId = new Map(items.map(i => [i.id, i])), key = names.map(norm)
    items.forEach((it, n) => { for (const w of new Set(it.w.trim().split(' ').map(stem))) { let l = post.get(w); if (!l) post.set(w, l = []); l.push(n) } })
    return x => {
      if (x.id && byId.has(x.id)) return { state: 'sure', options: [byId.get(x.id)] }
      const p = norm(x.pokemon), dex = x.dex ? +x.dex.replace(/\D/g, '') : p ? key.indexOf(p) + 1 : 0, text = norm([x.name, dex ? '' : x.pokemon, x.set, x.line].join(' ')), t = [...new Set(words(text).filter(w => !SKIP.has(w)).map(stem))], ja = text.match(/[^\x00-\u024f\s]{2,}/g) || [], total = t.length + ja.length
      const clash = it => dex && !it.dex.includes(dex) || x.number && it.number && !sameNumber(it.number, x.number) && !sameNumber(x.number, it.number) || x.year && it.year && x.year !== it.year || x.lang && it.lang && norm(x.lang).slice(0, 2) !== norm(it.lang).slice(0, 2)
      const score = new Map; for (const w of t) for (const n of post.get(w) || []) score.set(n, (score.get(n) || 0) + 1)
      if (!t.length && (dex || x.number || ja.length)) items.forEach((it, n) => { if (dex ? it.dex.includes(dex) : ja.length ? ja.some(j => it.k.includes(j)) : it.number && sameNumber(it.number, x.number)) score.set(n, 0) })
      let hits = []; for (const [n, s] of score) { const it = items[n]; if (!clash(it)) hits.push([it, total ? (s + ja.filter(j => it.k.includes(j)).length) / total : 1, x.number && it.number ? 1 : 0]) }
      const full = hits.filter(h => h[1] === 1), same = full.filter(h => norm(h[0].title) === norm(x.name)); if (same.length === 1 && (!x.number || same[0][2])) return { state: 'sure', options: [same[0][0]] }
      const proven = x.number ? full.filter(h => h[2]) : full, rest = (full.length ? (proven.length ? proven : full) : hits.filter(h => h[1] >= .6)).sort((a, b) => b[1] - a[1] || b[2] - a[2])
      if (full.length === 1 && proven.length === 1 && total + !!dex + !!x.number > 1) return { state: 'sure', options: [full[0][0]] }
      return rest.length ? { state: 'choose', options: rest.slice(0, 25).map(h => h[0]), more: Math.max(0, rest.length - 25) } : { state: 'none', options: [] }
    }
  }
  // How many of the items under each value of key (a line or a set) are in the collection: Map of value -> { have, all }.
  function progress(items, has, key) {
    const m = new Map; for (const i of items) if (i[key]) { let r = m.get(i[key]); if (!r) m.set(i[key], r = { have: 0, all: 0 }); r.all++; if (has(i) === 'owned') r.have++ }
    return m
  }
  // Every Pokémon a text names, as Pokédex numbers.
  const dexIn = (text, names) => { const s = ` ${norm(text)} `, out = names.map((x, i) => [s.search(new RegExp(`[^a-z0-9]${norm(x).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?![a-z0-9])`)), i + 1, x.length]).filter(x => x[0] >= 0).sort((a, b) => a[0] - b[0] || b[2] - a[2]); return out.filter((x, i) => !i || x[0] !== out[i - 1][0]).map(x => x[1]) }

  return { progress, sameNumber, spare, narrow, make, parse, columns, records, matcher, dexIn, FIELDS, norm, unpack, search, filter, sort, layout, label, swap, region }
})()
if (typeof module !== 'undefined') module.exports = Core
