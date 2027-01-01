// Search, sorting and binder layout. No page code here, so tests/core_test.js can run it on its own.
const Core = (() => {
  // Accents, quotes and apostrophes don't count: a phone types Misty’s where the catalogue may say Misty's.
  // Hiragana reads as katakana, and wide or narrow Japanese forms (Ｐ, ﾋﾟ) as the usual ones.
  const norm = s => { s = String(s ?? '').toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f'’‘ʼ`´"“”]/g, ''); return /[ぁ-ゖ]/.test(s) ? s.replace(/[ぁ-ゖ]/g, c => String.fromCharCode(c.charCodeAt(0) + 96)) : s }
  // A name written without its spaces and marks: hooh, mrmime, porygonz.
  const joined = s => norm(s).replace(/[^a-z0-9]+/g, '')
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
  const spelt = (en, ja, once) => { const s = once(en + ' ' + ja), t = /[^a-z ]/i.test(en) || en.includes(' ') ? joined(en) : ''; return t && !s.includes(t) ? s + ' ' + t : s }
  function make(i, c, maker = '', once = norm) {
    const k = [norm(i.title), once(i.set || ''), once(maker), ...i.dex.map(d => spelt(c.names[d - 1], c.names_ja[d - 1], once))].join(' ')
    return { ...i, line: i.line || null, set: i.set || null, year: i.year || null, number: i.number || null, poke: i.dex.length ? c.names[i.dex[0] - 1] : null, k, w: spaced(k) }
  }
  const spaced = k => ` ${k.replace(/[^a-z0-9]+/g, ' ').trim()} `.replace(/ 0+(?=\d)/g, ' '), words = k => spaced(k).split(' ').filter(Boolean)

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
  // Commas and other marks around a word are dropped, unless the mark is all there is.
  const tokens = q => norm(q).split(/[\s,;]+/).filter(Boolean).map(t => t.replace(/^[([]+|[)\].:!?]+$/g, '') || t)
  const plainNumber = new Map, numberKey = x => { let v = plainNumber.get(x); if (v === undefined) { if (plainNumber.size > 50000) plainNumber.clear(); plainNumber.set(x, v = norm(x).replace(/\s+/g, '').replace(/(^|[^0-9])0+(?=\d)/g, '$1')) } return v }      // importing a list compares the same numbers thousands of times
  const sameNumber = (a, b) => { const x = numberKey(a), y = numberKey(b); return x === y || x.split('/')[0] === y }

  const spare = i => Math.max(0, (+i.qty || 1) - (+i.keep || 1))       // copies beyond the ones the owner means to keep
  const TCG = 'TCG cards'
  const some = v => [].concat(v || []).filter(Boolean)
  // One item at random, never the one just shown. Official cards are most of the catalogue, so beside other items they come up at most one time in four.
  const random = (items, last, roll = Math.random) => {
    const two = [[], []]; for (const i of items) if (i.id !== last) two[+(i.kind === TCG)].push(i)
    const [other, tcg] = two, from = roll() < (other.length ? Math.min(.25, tcg.length / (other.length + tcg.length)) : 1) ? tcg : other
    return from[Math.floor(roll() * from.length)]
  }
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
  const az = texts => texts.sort(collate.compare)        // browsers sort much faster when they get their own comparison as it is, not inside another function
  // Each different text gets its place in the order once, and items are then compared by place. The places are kept while they cover the texts asked for.
  // The quick plain sort first leaves the slow language-aware one a list that is nearly in order, which halves the work and can't change the result.
  const placed = {}
  function places(k, vs) {
    const was = placed[k]; if (was && vs.every(v => was.has(v))) return was
    const all = az([...vs].sort().filter((v, i, l) => !i || v !== l[i - 1])), m = new Map; let r = 0
    all.forEach((v, i) => m.set(v, i && collate.compare(all[i - 1], v) ? ++r : r)); if (all.length > 500) placed[k] = m; return m
  }
  // Works out those places ahead of time, so the sort itself is quick.
  const ready = (items, k) => { if (items.length > 500) places(k, items.map(KEY[k]).filter(v => typeof v === 'string')) }
  // Unknown values go last whichever way the order runs. Ties fall back to Pokédex number, set, item number, then name.
  function sort(items, by, desc = false) {
    const keys = [by, ...(by === 'set' ? ['number', 'dex', 'name'] : ['dex', 'set', 'number', 'name']).filter(k => k !== by)], big = items.length > 500
    const col = (k, c) => { const vs = items.map(KEY[k]); if (!big || c && k === 'name') return vs; const t = vs.filter(v => typeof v === 'string'); if (!t.length) return vs; const m = places(k, t); return vs.map(v => typeof v === 'string' ? m.get(v) : v) }      // names only settle the last few ties, so they are compared as they are
    const few = big && by === 'name', cols = (few ? [by] : keys).map(col)      // hardly any two names are the same, so what settles a tie is read from those items alone
    const at = (c, i) => cols[c] ? cols[c][i] : KEY[keys[c]](items[i])
    return items.map((_, i) => i).sort((a, b) => {
      for (let c = 0; c < keys.length; c++) { const x = at(c, a), y = at(c, b); if (x === y) continue; if (x == null) return 1; if (y == null) return -1; const r = cmp(x, y); if (r) return c || !desc ? r : -r }
      return a - b
    }).map(i => items[i])
  }
  function search(items, f, has) {
    const hits = filter(items, f, has)
    if (f.sort && f.sort !== 'best') return sort(hits.map(h => h[0]), f.sort, f.desc)
    if (!tokens(f.q).length) return hits.map(h => h[0])
    return hits.map((h, i) => [...h, i]).sort((a, b) => b[1] - a[1] || a[2] - b[2]).map(h => h[0])
  }

  const initial = s => (norm(s)[0] || '#').toUpperCase()
  const GROUP = { dex: i => i.dex.length ? region(i.dex[0]) : 'No Pokémon named', pokemon: i => i.poke ? initial(i.poke) : 'No Pokémon named', name: i => initial(i.title), year: i => i.year ? String(i.year) : 'Year unknown', kind: i => i.kind, set: i => i.set || 'No set' }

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
    name: 'Item name', pokemon: 'Pokémon', dex: 'Pokédex number', set: 'Set', number: 'Item number', kind: 'Product type', line: 'Brand or line', year: 'Year', lang: 'Language', qty: 'Copies', keep: 'Copies to keep', condition: 'Condition', paid: 'Price paid', currency: 'Currency', acquired: 'Date you got it', value: 'Your estimate', note: 'Notes', list: 'Have or want', most: 'Most you’d pay', priority: 'Priority', id: 'Catalogue id'
  }
  const HEADS = {
    name: 'item name,name,item,title,card,card name,product,description', pokemon: 'pokemon,character,species,pokemon name', dex: 'dex,pokedex,pokedex number,dex number,dex no,national dex,pokedex no', set: 'set,set name,series,expansion', number: 'number,no,item number,card number,card no,item no,#', kind: 'type,product type,category,kind', line: 'brand,maker,line,manufacturer,brand or line,company',
    year: 'year,release year,released,year of release', lang: 'language,lang', qty: 'copies,qty,quantity,count,amount,how many', keep: 'copies to keep,keep', condition: 'condition,grade,cond', paid: 'paid,price paid,price,cost,purchase price,paid in total,bought for', value: 'your estimate,estimate,estimated value,value,current value,worth', currency: 'currency', acquired: 'date you got it,date,acquired,date acquired,purchase date,date bought,bought', note: 'notes,note,comments,comment', list: 'have or want,status,list,owned', most: 'most youd pay,max price,target price,budget', priority: 'priority', id: 'catalogue id,catalog id,id'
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
    const at = f => map.indexOf(f), get = (r, f) => at(f) < 0 ? '' : String(r[at(f)] ?? '').trim().replace(/^'(?=[=+@-])/, ''), dayFirst = rows.some(r => +(get(r, 'acquired').match(/^(\d{1,2})[-/.]\d{1,2}[-/.]/)?.[1] || 0) > 12)
    return rows.map(r => {
      const x = {}, bad = []; for (const f of ['id', 'name', 'pokemon', 'dex', 'set', 'number', 'kind', 'line', 'year', 'lang', 'condition']) x[f] = get(r, f)
      const miss = (f, v) => { bad.push(`${FIELDS[f]}: ${v}`); return null }, num = v => /^\d+(\.0+)?$/.test(v) ? Math.trunc(+v) : null; let v
      x.qty = (v = get(r, 'qty')) ? num(v) || miss('qty', v) : null; x.keep = (v = get(r, 'keep')) ? num(v) || miss('keep', v) : null; x.priority = (v = norm(get(r, 'priority'))) ? { h: 'high', n: 'normal', l: 'low' }[v[0]] || miss('priority', get(r, 'priority')) : null; if (x.condition.length > 60) x.condition = miss('condition', x.condition) || ''; x.acquired = (v = get(r, 'acquired')) ? day(v, dayFirst, o.today) || miss('acquired', v) : null; if (x.year) { const y = x.year.match(/\b(19|20)\d\d\b/); x.year = y ? +y[0] : miss('year', x.year) } else x.year = null
      const cur = (v = get(r, 'currency')) ? price('0' + v)?.[1] || miss('currency', v) : null
      for (const f of ['paid', 'value', 'most']) { v = get(r, f); const p = v && price(v); x[f] = v ? p ? p[0] : miss(f, v) : null; if (p && (p[1] || cur)) x.currency = p[1] || cur }
      const l = norm(get(r, 'list')); x.list = /^(want|wish|missing|need|no$|false$)/.test(l) ? 'wanted' : /^(have|own|got|yes$|true$|collection|x$)/.test(l) ? 'owned' : (l && miss('list', get(r, 'list')), o.list || 'owned')
      v = get(r, 'note'); x.note = (v.length + bad.join('\n').length < 1000 ? [v, ...bad] : [...bad, v]).filter(Boolean).join('\n'); x.bad = bad; x.text = [x.name, x.pokemon, x.set, x.number && 'No. ' + x.number, x.year].filter(Boolean).join(', ') || x.id || 'Empty row'; return x
    })
  }
  const SKIP = new Set('pokemon card cards the a an of and for with item no number'.split(' ')), stem = t => t.length > 3 ? t.replace(/s$/, '') : t
  // Finds each record in the catalogue. "sure" only when one entry holds every word and nothing contradicts it.
  function matcher(items, names, moved = {}) {        // moved: merged entries, old id to new, so a list saved before a merge still finds them
    const post = new Map, byId = new Map(items.map(i => [i.id, i])), key = names.map(norm), score = new Uint16Array(items.length)      // score: how many of a record's words each item has, cleared after every record
    items.forEach((it, n) => { for (const w of new Set(it.w.trim().split(' ').map(stem))) { let l = post.get(w); if (!l) post.set(w, l = []); l.push(n) } })
    return x => {
      const known = x.id && (byId.get(x.id) || Object.hasOwn(moved || {}, x.id) && byId.get(moved[x.id])); if (known) return { state: 'sure', options: [known] }
      const p = norm(x.pokemon), dex = x.dex ? +(x.dex.match(/\d{1,3}(,\d{3})(?!\d)|\d+/)?.[0] || '').replace(',', '') : p ? key.indexOf(p) + 1 : 0, text = norm([x.name, dex ? '' : x.pokemon, x.set, x.line].join(' ')), t = [...new Set(words(text).filter(w => !SKIP.has(w)).map(stem))], ja = text.match(/[^\x00-\u024f\s]{2,}/g) || [], total = t.length + ja.length
      const clash = it => dex && !it.dex.includes(dex) || x.number && it.number && !sameNumber(it.number, x.number) && !sameNumber(x.number, it.number) || x.year && it.year && x.year !== it.year || x.lang && it.lang && norm(x.lang).slice(0, 2) !== norm(it.lang).slice(0, 2)
      const seen = []; for (const w of t) for (const n of post.get(w) || []) if (!score[n]++) seen.push(n)
      if (!t.length && (dex || x.number || ja.length)) items.forEach((it, n) => { if (dex ? it.dex.includes(dex) : ja.length ? ja.some(j => it.k.includes(j)) : it.number && sameNumber(it.number, x.number)) seen.push(n) })
      // Items with too few of the words are passed over first, because comparing the rest of the record is the slow part.
      let hits = []; for (const n of seen) { const it = items[n], s = score[n]; score[n] = 0; if (total && (s + ja.length) / total < .6 || clash(it)) continue; hits.push([it, total ? (s + ja.filter(j => it.k.includes(j)).length) / total : 1, x.number && it.number ? 1 : 0]) }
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

  // ---- stats and export -----------------------------------------------------------------------
  // rows are { item, rec }: a catalogue or own item, and what the owner wrote about it. Money in different currencies is never added up.
  function stats(rows, total) {
    const tally = (f, w = () => 1) => { const m = new Map; for (const r of rows) { const k = f(r); if (k != null) m.set(k, (m.get(k) || 0) + w(r)) } return [...m] }, sum = k => { const m = {}; for (const { rec: r } of rows) if (r[k] != null) m[r.currency] = (m[r.currency] || 0) + r[k]; return m }
    const dex = new Set(rows.flatMap(r => r.item.dex)), most = (a, b) => b[1] - a[1], five = y => y - y % 5; let from = 1
    const regions = REGIONS.map(([to, name]) => { const r = [name, 0, Math.min(to, total) - from + 1]; for (let d = from; d <= to; d++) if (dex.has(d)) r[1]++; from = to + 1; return r }).filter(r => r[2] > 0)
    const spent = {}; for (const { rec: r } of rows) if (r.paid) { const y = r.acquired ? r.acquired.slice(0, 4) : 'No date noted', c = spent[r.currency] ||= {}; c[y] = (c[y] || 0) + r.paid }
    return {
      items: rows.length, copies: rows.reduce((a, r) => a + (+r.rec.qty || 1), 0), spare: rows.reduce((a, r) => a + spare(r.rec), 0), dex: dex.size, regions, paid: sum('paid'), value: sum('value'), priced: rows.filter(r => r.rec.paid != null).length, valued: rows.filter(r => r.rec.value != null).length,
      spent: Object.entries(spent).map(([c, y]) => [c, Object.entries(y).sort((a, b) => a[0] < b[0] ? -1 : 1)]), kinds: tally(r => r.item.kind).sort(most), lines: tally(r => r.item.line || 'No brand noted').sort(most),
      years: tally(r => r.item.year ? five(r.item.year) : 'Year unknown').sort((a, b) => (typeof a[0] === 'string') - (typeof b[0] === 'string') || a[0] - b[0]).map(([y, c]) => [typeof y === 'number' ? `${y} to ${y + 4}` : y, c])
    }
  }
  // Headings are the ones the import reads, so an exported file can be brought back in. rows also carry list: 'owned' or 'wanted'.
  const OUT = ['name', 'pokemon', 'dex', 'set', 'number', 'kind', 'line', 'year', 'lang', 'list', 'qty', 'keep', 'condition', 'paid', 'value', 'currency', 'acquired', 'most', 'priority', 'note', 'id']
  const table = (rows, names) => [OUT.map(k => FIELDS[k]), ...rows.map(({ item: i, rec: r, list }) => {
    const own = list === 'owned', x = { name: i.title, pokemon: i.dex.map(d => names[d - 1]).join(', '), dex: i.dex.length === 1 ? i.dex[0] : i.dex.join(', '), set: i.set, number: i.number, kind: i.kind, line: i.line, year: i.year, lang: i.lang, list: own ? 'Have' : 'Want', qty: own ? +r.qty || 1 : null, keep: own && r.keep > 1 ? +r.keep : null, priority: { high: 'High', low: 'Low' }[!own && r.priority], condition: r.condition, paid: r.paid, value: r.value, currency: r.paid != null || r.value != null || r.most != null ? r.currency : null, acquired: r.acquired, most: r.most, note: r.note, id: i.id }
    return OUT.map(k => x[k] ?? '')
  })]
  // A cell that starts like a formula gets an apostrophe, so a spreadsheet shows it as text. The mark at the start tells Excel the file is UTF-8.
  const csv = rows => '\uFEFF' + rows.map(r => r.map(v => { const s = typeof v === 'string' && /^[=+@-]/.test(v) ? "'" + v : String(v); return /[",\n\r;\t']/.test(s) ? `"${s.replace(/"/g, '""')}"` : s }).join(',')).join('\r\n') + '\r\n'
  // A one-sheet .xlsx: a zip of small XML files, stored without compression. Text stays text, so "10/12" doesn't turn into a date.
  function xlsx(rows, name = 'Collection') {
    const xml = s => String(s).replace(/[^\t\n\r\u0020-\uFFFD]|[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/g, '').replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`), col = n => n < 26 ? String.fromCharCode(65 + n) : col(Math.floor(n / 26) - 1) + col(n % 26), ns = 'http://schemas.openxmlformats.org/', head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    const width = rows[0].map((_, c) => Math.min(48, Math.max(8, ...rows.slice(0, 400).map(r => String(r[c]).split('\n')[0].length + 2)))), sheet = rows.map((r, y) => `<row r="${y + 1}">${r.map((v, x) => v === '' ? '' : typeof v === 'number' ? `<c r="${col(x)}${y + 1}"><v>${v}</v></c>` : `<c r="${col(x)}${y + 1}" t="inlineStr"${y ? '' : ' s="1"'}><is><t xml:space="preserve">${xml(v)}</t></is></c>`).join('')}</row>`).join('')
    const parts = {
      '[Content_Types].xml': `<Types xmlns="${ns}package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>`,
      '_rels/.rels': `<Relationships xmlns="${ns}package/2006/relationships"><Relationship Id="rId1" Type="${ns}officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>`,
      'xl/workbook.xml': `<workbook xmlns="${ns}spreadsheetml/2006/main" xmlns:r="${ns}officeDocument/2006/relationships"><sheets><sheet name="${xml(name)}" sheetId="1" r:id="rId1"/></sheets></workbook>`,
      'xl/_rels/workbook.xml.rels': `<Relationships xmlns="${ns}package/2006/relationships"><Relationship Id="rId1" Type="${ns}officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="${ns}officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>`,
      'xl/styles.xml': `<styleSheet xmlns="${ns}spreadsheetml/2006/main"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>`,
      'xl/worksheets/sheet1.xml': `<worksheet xmlns="${ns}spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>${width.map((w, i) => `<col min="${i + 1}" max="${i + 1}" width="${w}" customWidth="1"/>`).join('')}</cols><sheetData>${sheet}</sheetData></worksheet>`
    }
    const T = Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? n >>> 1 ^ 0xEDB88320 : n >>> 1; return n >>> 0 }), crc = b => { let c = ~0; for (const x of b) c = T[(c ^ x) & 255] ^ c >>> 8; return ~c >>> 0 }
    const enc = new TextEncoder, out = [], list = []; let at = 0; const put = b => { out.push(b); at += b.length }, rec = (sig, f) => { const b = new Uint8Array(4 + f.reduce((a, x) => a + x[1], 0)), v = new DataView(b.buffer); v.setUint32(0, sig, true); let o = 4; for (const [n, s] of f) { s === 2 ? v.setUint16(o, n, true) : v.setUint32(o, n, true); o += s } return b }
    for (const [n, s] of Object.entries(parts)) { const f = enc.encode(n), d = enc.encode(head + s), same = [[20, 2], [0x800, 2], [0, 2], [0, 2], [33, 2], [crc(d), 4], [d.length, 4], [d.length, 4], [f.length, 2], [0, 2]]; list.push([same, f, at]); put(rec(0x04034b50, same)); put(f); put(d) }
    const start = at; for (const [same, f, o] of list) { put(rec(0x02014b50, [[20, 2], ...same, [0, 2], [0, 2], [0, 2], [0, 4], [o, 4]])); put(f) }
    put(rec(0x06054b50, [[0, 2], [0, 2], [list.length, 2], [list.length, 2], [at - start, 4], [start, 4], [0, 2]])); const all = new Uint8Array(at); let o = 0; for (const b of out) { all.set(b, o); o += b.length } return all
  }

  // A list to send to other collectors. Only the item, its condition, the spare copies and a high priority go in: never prices, notes, dates or photos.
  // rows are { item, rec, list }, already in the order they should appear. Sets keep that order, each named once.
  function trade(rows) {
    const part = list => { const m = new Map; for (const { item: i, rec: r, list: l } of rows) if (l === list) { const k = i.set || i.line || 'Other items'; if (!m.has(k)) m.set(k, []); const no = i.number && !norm(i.title).includes(norm(i.number)) ? `, No. ${i.number}` : '', c = spare(r); m.get(k).push({ id: i.id, text: String(i.title).replace(/\s+/g, ' ') + no, note: (list === 'owned' ? [c > 1 && `${c} spare`, String(r.condition || '').replace(/\s+/g, ' ')] : [r.priority === 'high' && 'most wanted']).filter(Boolean).join(', ') }) } return [...m] }
    return { have: part('owned'), want: part('wanted') }
  }
  function tradeText(t, head, note = '') {
    const part = (name, sets) => sets.length ? `\n${name}\n` + sets.map(([s, l]) => `\n${s}\n${l.map(x => `- ${x.text}${x.note ? ` (${x.note})` : ''}\n`).join('')}`).join('') : ''
    return `${head}\n${note ? note + '\n' : ''}${part('FOR TRADE', t.have)}${part('LOOKING FOR', t.want)}`
  }

  // The Pokémon a typed name means, in English or Japanese, or null.
  function named(t, names, ja = []) {
    const q = norm(t).trim(); if (!q) return null; let at = names.findIndex(x => norm(x) === q); if (at < 0) at = ja.findIndex(x => norm(x) === q)
    if (at < 0) { const j = joined(t), hits = j ? names.map((x, i) => joined(x) === j ? i : -1).filter(i => i >= 0) : []; if (hits.length === 1) at = hits[0] }        // "nidoran" could be either one
    return at < 0 ? null : at + 1
  }
  return { az, ready, trade, tradeText, named, progress, price, sameNumber, stats, table, csv, xlsx, spare, narrow, make, parse, columns, records, matcher, dexIn, FIELDS, norm, unpack, search, filter, random, sort, layout, label, swap, region }
})()
if (typeof module !== 'undefined') module.exports = Core
