// node tests/core_test.js   (tests/test_collection.py runs it when Node is installed)
const assert = require('assert'), C = require('../web/core.js')
const names = Array.from({ length: 1025 }, (_, i) => 'P' + (i + 1)), ja = names.map(() => 'x')
names[24] = 'Pikachu'; ja[24] = 'ピカチュウ'; names[5] = 'Charizard'; names[150] = 'Mew'; names[149] = 'Mewtwo'
const cat = {
  names, names_ja: ja, kinds: ['Cards', 'Stickers'], lines: ['Topsun', 'Amada'], languages: [null, 'Japanese'], sets: [{ name: 'Topsun gum cards', maker: 'Topsun' }, { name: 'Seals', maker: 'Amada' }],
  items: [['a', 'Topsun Pikachu 25', 0, 0, [25], 0, 0, 1997, '25', 1], ['b', 'Seal Charizard 025', 1, 0, [6], 1, 1, null, '025', 1], ['c', 'Seal Pikachu 3', 1, 0, [25], 1, 1, 2001, '3', 0],
  ['d', 'Seal Mewtwo', 1, 0, [150], 1, 1, 1999, null, 0], ['e', 'Seal Mew 10', 1, 0, [151], 1, 1, 1999, '10', 0], ['f', 'Seal Officer Jenny', 1, 0, [], 1, 1, 2000, '2', 0]]
}
const I = C.unpack(cat), ids = x => x.map(i => i && i.id).join(''), S = (f, h) => ids(C.search(I, f, h))
assert.equal(S({ q: '#25' }), 'ac')                                        // Pokédex number only
assert.equal(S({ q: '25' }), 'abc')                                        // item number first, then Pokédex number
assert.equal(S({ q: 'ピカチュウ' }), 'ac')
assert.equal(S({ q: 'mew' }), 'ed')                                        // the whole word outranks Mewtwo
assert.equal(S({ dex: 151 }), 'e')
assert.equal(S({ dex_from: 100, dex_to: 151 }), 'de')
assert.equal(S({ dex_from: 6 }), 'b')
assert.equal(S({ number: '25' }), 'ab')
assert.equal(S({ year_to: 1999 }), 'ade')                                  // unknown years never pass a year filter
{ // a random item: cards at most one time in four beside other items, by their share when that is smaller, and never the item just shown
  const mk = (n, kind) => Array.from({ length: n }, (_, i) => ({ id: kind + i, kind })), T = mk(90, 'TCG cards'), O = mk(10, 'Plush'), rolls = (...r) => () => r.shift()
  assert.equal(C.random([...T, ...O], null, rolls(.24, 0)).id, 'TCG cards0'); assert.equal(C.random([...T, ...O], null, rolls(.26, .999)).id, 'Plush9')
  assert.equal(C.random([T[0], ...O], null, rolls(.1, 0)).id, 'Plush0'); assert.equal(C.random(T, null, rolls(.99, .999)).id, 'TCG cards89'); assert.equal(C.random(O, null, rolls(0, 0)).id, 'Plush0')
  assert.equal(C.random(O.slice(0, 2), 'Plush0', rolls(.5, 0)).id, 'Plush1'); assert.equal(C.random([O[0]], 'Plush0'), undefined); assert.equal(C.random([]), undefined)
}
assert.deepEqual(C.az(['No. 10', 'no. 9', 'Éclair', 'eclipse', 'No. 009b']), ['Éclair', 'eclipse', 'no. 9', 'No. 009b', 'No. 10'])
assert.equal(S({ sort: 'year' }), 'adefcb'); assert.equal(S({ sort: 'year', desc: true }), 'cfdeab')     // unknown last both ways
assert.equal(S({ sort: 'dex' }), 'bcadef'); assert.equal(S({ sort: 'number' }), 'fcebad')
assert.equal(S({ sort: 'pokemon' }), 'bedcaf')
const has = i => ({ a: 'owned', c: 'wanted' })[i.id] || ''
assert.equal(S({ mine: 'owned' }, has), 'a'); assert.equal(S({ mine: 'neither' }, has), 'bdef'); assert.equal(S({ mine: 'missing' }, has), 'bcdef')

const by = s => [...s].map(x => I.find(i => i.id === x)), B = o => ({ pockets: 4, fill: 'auto', sort: 'dex', rule: {}, slots: [], ...o }), L = (o, m, w = '') => C.layout(B(o), by(m), by(w)).map(i => i ? i.id : '-').join('')
assert.equal(L({}, 'edcba'), 'bcade')
assert.equal(L({ rule: { kind: 'Stickers' } }, 'abc'), 'bc')
assert.equal(L({ breaks: true, sort: 'year' }, 'acde'), 'a---de--c')
assert.equal(L({ sort: 'hand', slots: ['c', null, 'a'] }, 'abc'), 'c-ab')    // new items go to the back
assert.equal(L({ sort: 'hand', slots: ['c', null, 'a'] }, 'ab'), '--ab')     // an item that left leaves its pocket empty
assert.equal(L({ fill: 'hand', slots: ['c', 'a'] }, 'abc'), 'ca')
assert.equal(L({ wanted: true }, 'a', 'cb'), 'bca'); assert.equal(L({}, 'a', 'cb'), 'a')
assert(C.layout(B({ wanted: true }), by('a'), by('ca')).filter(i => i.ghost).map(i => i.id).join('') === 'c')
assert.deepEqual(C.swap(['a', 'b'], 0, 3), [null, 'b', null, 'a']); assert.deepEqual(C.swap(['a', 'b'], 0, 1), ['b', 'a'])
assert.equal(C.label(B({ sort: 'dex' }), by('ade')), 'Kanto')

{ const [x, y, z] = [0, 1, 2].map(bulba => ({ ...I[0], id: 'n' + bulba, bulba })), own = { ...I[0], id: 'o', own: true }, ids = f => C.filter([x, y, z, own], f).map(r => r[0].id).join(); assert.equal(ids({ bulba: 'only' }), 'n2'); assert.equal(ids({ bulba: 'other' }), 'n0,n1,o') }
{ const [x, y] = ['TCG cards', 'Cards'].map(kind => ({ ...I[0], id: kind, kind })), ids = scope => C.filter([x, y], { scope }).map(r => r[0].id).join(); assert.equal(ids('tcg'), 'TCG cards'); assert.equal(ids('non'), 'Cards'); assert.equal(ids(''), 'TCG cards,Cards') }
{ const many = Array.from({ length: 700 }, (_, i) => ({ ...I[i % I.length], id: 'm' + i, title: 'T' + (i * 37 % 700) })), a = C.sort(many, 'name').map(i => i.id), b = [...many].sort((p, q) => p.title.localeCompare(q.title, 'en', { numeric: true })).map(i => i.id); assert.deepEqual(a, b); assert.deepEqual(C.sort(many, 'year').filter(i => !i.year), C.sort(many, 'year').slice(-many.filter(i => !i.year).length)) }
// several brands in one binder, missing items, spare copies
assert.equal(S({ kind: ['Stickers', 'Cards'] }), S({})); assert.equal(S({ dex: [150, 151] }), S({ dex: 150 }) + S({ dex: 151 }).replace(new RegExp(`[${S({ dex: 150 }) || ' '}]`, 'g'), ''))
assert.equal(C.spare({ qty: 3 }), 2); assert.equal(C.spare({ qty: 3, keep: 2 }), 1); assert.equal(C.spare({ qty: 1, keep: 4 }), 0)
{
  const lay = (o, m, w = '') => C.layout(B(o), by(m), by(w), I, names), show = l => l.map(i => i ? i.id + (i.gap ? '?' : i.ghost ? '~' : '') : '-').join('')
  assert.equal(show(lay({ missing: true, rule: { kind: 'Stickers' } }, 'b')), show(C.sort(by(S({ kind: 'Stickers' })), 'dex').map(i => i.id === 'b' ? i : { ...i, gap: true })))
  assert.equal(show(lay({ missing: true }, 'b')), 'b')         // never the whole catalogue by accident
  const spareOnly = C.layout(B({ rule: { spare: true } }), [{ ...by('a')[0], qty: 2 }, { ...by('b')[0], qty: 2, keep: 2 }], []); assert.equal(show(spareOnly), 'a')
  // one of every Pokémon: one pocket each, no item twice, and a chosen item wins
  const d = by('a')[0].dex[0], same = I.filter(i => i.dex.includes(d)), all = lay({ fill: 'dex' }, 'abcdef'), used = all.filter(i => i.id).map(i => i.id)
  assert.equal(all.length, names.length); assert.equal(new Set(used).size, used.length); assert(all.every((i, k) => i.slot === k + 1 && (!i.id || i.dex.includes(k + 1))))
  for (const i of same) assert.equal(lay({ fill: 'dex', picks: { [d]: i.id } }, 'abcdef')[d - 1].id, i.id)
  assert(lay({ fill: 'dex', wanted: true }, '', 'a')[d - 1].ghost); assert(lay({ fill: 'dex' }, '', 'a')[d - 1].gap)
  assert.equal(lay({ fill: 'dex', rule: { dex_from: 1, dex_to: 3 } }, 'a').length, Math.min(3, names.length))
}

// importing
const rec = (t, o) => { const r = C.parse(t), c = C.columns(r); return C.records(c.head ? r.slice(1) : r, c.map, o) }, M = C.matcher(I, names), hit = (t, o) => rec(t, o).map(x => { const m = M(x); return m.state + ':' + m.options.map(i => i.id).join('') }).join(' ')
assert.deepEqual(C.parse('Name;Notes\n"a; ""b""\nc";2\n\n'), [['Name', 'Notes'], ['a; "b"\nc', '2']])
assert.deepEqual(C.parse('Topsun Pikachu, blue\nSeal Mew'), [['Topsun Pikachu, blue'], ['Seal Mew']])      // a plain list keeps its commas
assert.equal(hit('Topsun Pikachu 25\nSeal Mew\nPikachu\nBogus thing'), 'sure:a sure:e choose:ac none:')
assert.equal(hit('Pokémon,Number\nPikachu,3\nPikachu,99\nCharizard,25'), 'sure:c none: sure:b')          // a number that differs rules an entry out
assert.equal(hit('Name,Year\nSeal Pikachu,1999\nSeal Charizard,1999'), 'none: sure:b')                    // an unknown year is no contradiction
assert.equal(hit('Name,Number\nSeal Mewtwo,7'), 'choose:d')                                                // but an unknown number is never "sure"
assert.equal(hit('ピカチュウ'), 'choose:ac')
const v = rec('Item,Qty,Price,Date,Status\nx,2,"¥1,500",25/12/2024,want\ny,two,"12,50",3/4/2024,own\nz,1,$8,2999-01-01,', { today: '2026-12-29' })
assert.deepEqual([v[0].qty, v[0].paid, v[0].currency, v[0].acquired, v[0].list], [2, 1500, 'JPY', '2024-12-25', 'wanted']); assert.deepEqual([v[1].qty, v[1].paid, v[1].acquired, v[1].note], [null, 12.5, '2024-04-03', 'Copies: two'])
assert.deepEqual([v[2].currency, v[2].acquired, v[2].bad.length], ['USD', null, 1])
assert.equal(C.records([['45000']], ['acquired'])[0].acquired, '2023-03-15')
// Copies to keep and priority survive a trip through a file, an id from before a merge finds the entry that took its place, and a condition too long for its field is kept in the notes.
{ const t = C.table([{ item: I[0], list: 'owned', rec: { qty: 3, keep: 2 } }, { item: I[1], list: 'wanted', rec: { priority: 'high' } }, { item: I[2], list: 'wanted', rec: { priority: 'normal' } }], names), c = C.columns(t), r = C.records(t.slice(1).map(x => x.map(String)), c.map); assert.deepEqual(r.map(x => [x.list, x.qty, x.keep, x.priority]), [['owned', 3, 2, null], ['wanted', null, null, 'high'], ['wanted', null, null, null]])
  const m = C.matcher(I, names, { gone: I[0].id })({ ...r[0], id: 'gone', name: 'something else' }); assert.deepEqual([m.state, m.options[0].id], ['sure', I[0].id])
  const long = C.records([['x', 'worn '.repeat(20)]], ['name', 'condition'])[0]; assert.equal(long.condition, ''); assert.match(long.note, /worn worn/); assert.equal(long.bad.length, 1) }
assert.deepEqual(C.dexIn('Mewtwo and Mew with Pikachu', names), [150, 151, 25])
const mineOwn = C.make({ id: 'own-1', title: 'Odd Mew', dex: [151], kind: 'Other items', own: true }, cat); assert.equal(S({ mine: 'own' }), ''); assert.equal(C.search([...I, mineOwn], { mine: 'own' })[0].id, 'own-1'); C.sort([...I, mineOwn], 'set')
{ // stats keep currencies apart, and an exported list can be read back in
  const names = ['Bulbasaur', 'Ivysaur', 'Venusaur'], it = (id, dex, o = {}) => ({ id, title: id, dex, kind: 'Cards', line: 'Topsun', set: 'S', number: '10/12', year: 1997, lang: 'Japanese', ...o })
  const R = [{ item: it('=cmd', [1, 3]), list: 'owned', rec: { qty: 3, keep: 1, paid: 1200, value: 0, currency: 'JPY', acquired: '2024-02-01', note: 'a "b",\nc' } }, { item: it('two', [1], { year: null, line: null }), list: 'owned', rec: { qty: 1, paid: 5.5, currency: 'USD' } }], s = C.stats(R, 3)
  assert.deepEqual([s.items, s.copies, s.spare, s.dex, s.paid, s.value, s.priced, s.valued], [2, 4, 2, 2, { JPY: 1200, USD: 5.5 }, { JPY: 0 }, 2, 1]); assert.deepEqual(s.regions, [['Kanto', 2, 3]]); assert.deepEqual(s.years, [['1995 to 1999', 1], ['Year unknown', 1]]); assert.deepEqual(s.spent, [['JPY', [['2024', 1200]]], ['USD', [['No date noted', 5.5]]]])
  const w = { item: it('three', [2]), list: 'wanted', rec: { priority: 'high', most: 9, currency: 'EUR' } }, rows = C.parse(C.csv(C.table([...R, w], names))), c = C.columns(rows); assert(c.head && c.map.every(Boolean)); const back = C.records(rows.slice(1), c.map)
  assert.deepEqual(back.map(x => [x.id, x.name, x.list, x.qty, x.paid, x.value, x.currency, x.acquired, x.most, x.bad.length]), [['=cmd', '=cmd', 'owned', 3, 1200, 0, 'JPY', '2024-02-01', null, 0], ['two', 'two', 'owned', 1, 5.5, null, 'USD', null, null, 0], ['three', 'three', 'wanted', null, null, null, 'EUR', null, 9, 0]]); assert.equal(back[0].note, 'a "b",\nc'); assert.equal(back[0].pokemon, 'Bulbasaur, Venusaur')
  assert.deepEqual(C.stats([], 3).paid, {})
}
{ // phones type curly quotes, people add commas, and neither may hide an item
  const J = C.unpack({ ...cat, items: [['a', "Misty's Psyduck", 0, 0, [], 0, 0, 1998, '1', 1], ['b', 'Farfetch’d', 0, 0, [], 0, 0, 1998, '2', 1], ['c', 'Topsun Pikachu', 0, 0, [25], 0, 0, 1997, '25', 1]] }), T = q => ids(C.search(J, { q }))
  for (const q of ["misty's psyduck", 'misty’s psyduck', 'mistys psyduck', 'psyduck, misty’s']) assert.equal(T(q), 'a', q)
  for (const q of ["farfetch'd", 'farfetch’d', 'farfetchd']) assert.equal(T(q), 'b', q)
  assert.equal(T('pikachu, topsun'), 'c'); assert.equal(T('“topsun pikachu”'), 'c')
}
{ // a Pokémon is found however its name is typed
  const names = ['Pikachu', 'Ho-Oh', 'Mr. Mime', 'Nidoran♀', 'Nidoran♂'], names_ja = ['ピカチュウ', 'ホウオウ', 'バリヤード', 'ニドラン♀', 'ニドラン♂'], J = C.unpack({ ...cat, names, names_ja, items: names.map((x, i) => ['abcde'[i], x + ' sticker', 0, 0, [i + 1], 0, 0, 1998, String(i + 1), 1]) })
  for (const [q, want] of [['ぴかちゅう', 'a'], ['ﾋﾟｶﾁｭｳ', 'a'], ['ピカチュウ', 'a'], ['Ｐｉｋａｃｈｕ', 'a'], ['hooh', 'b'], ['ho-oh', 'b'], ['ho oh', 'b'], ['ほうおう', 'b'], ['mrmime', 'c'], ['mr. mime', 'c'], ['nidoran', 'de'], ['にどらん', 'de']]) assert.equal(ids(C.search(J, { q })), want, q)
  for (const [q, want] of [['HOOH', 2], ['Mr Mime', 3], ['ぴかちゅう', 1], ['nidoran♂', 5], ['nidoran', null], ['', null], ['!', null], ['missingno', null]]) assert.equal(C.named(q, names, names_ja), want, q)
}
{ // a long list is ordered by the same rules as a short one, and the order it remembers doesn't leak into the next
  const word = ['Éclair', 'eclair 10', 'eclair 9', 'Zed', 'abra-2', 'Abra 12', 'x/3', null], big = Array.from({ length: 1400 }, (_, i) => ({ id: 'i' + i, title: word[i * 7 % 7] + ' ' + (i * 37 % 1400), dex: i % 5 ? [i * 13 % 90 + 1] : [], set: word[i % 8], number: i % 9 ? `${i * 31 % 200}/200` : null, year: i % 4 ? 1996 + i % 11 : null, kind: 'Cards' }))
  const co = new Intl.Collator('en', { numeric: true, sensitivity: 'base' }), K = { dex: i => i.dex[0] ?? null, set: i => i.set, number: i => i.number, name: i => i.title, year: i => i.year }, cmp = (a, b) => typeof a === 'number' ? a - b : co.compare(a, b)
  const plain = (x, by, desc) => [...x].sort((a, b) => { for (const k of [by, ...(by === 'set' ? ['number', 'dex', 'name'] : ['dex', 'set', 'number', 'name'])]) { const p = K[k](a), q = K[k](b), r = p == null ? (q == null ? 0 : 1) : q == null ? -1 : (k === by && desc ? -1 : 1) * cmp(p, q); if (r) return r } return 0 })
  for (const x of [big.slice(0, 700), big, big.slice(300)]) for (const by of Object.keys(K)) for (const desc of [false, true]) assert.deepEqual(C.sort(x, by, desc).map(i => i.id), plain(x, by, desc).map(i => i.id), by)
  // Names that differ only in capitals, accents or leading zeros share a place, and working the places out early changes nothing.
  const odd = big.map((it, i) => ({ ...it, title: [it.title.toUpperCase(), it.title + ' é', it.title + ' E', it.title + ' 7', it.title + ' 007'][i % 5] })), names = x => C.sort(x, 'name').map(i => i.id)
  assert.deepEqual(names(odd), plain(odd, 'name', false).map(i => i.id)); C.ready([...big, ...odd], 'name'); C.ready(odd.slice(0, 9), 'name'); assert.deepEqual(names(odd), plain(odd, 'name', false).map(i => i.id))
}
{ // a trade list says what the item is and nothing private
  const it = (id, title, o = {}) => ({ id, title, dex: [], set: 'S', number: null, ...o }), priv = { paid: 11111, value: 22222, most: 33333, currency: 'JPY', note: 'SECRET', acquired: '2024-02-03', photo: 'x.jpg' }
  const t = C.trade([{ item: it('a', 'Topsun Pikachu 25', { number: '25' }), list: 'owned', rec: { qty: 4, keep: 1, condition: 'Near\nmint', ...priv } }, { item: it('b', 'Mew', { set: null, number: '7/9' }), list: 'owned', rec: { qty: 2, keep: 1, ...priv } }, { item: it('c', 'Eevee'), list: 'wanted', rec: { priority: 'high', ...priv } }, { item: it('d', 'Ditto'), list: 'wanted', rec: { priority: 'low' } }])
  assert.equal(C.tradeText(t, 'Trade list', 'Hello'), 'Trade list\nHello\n\nFOR TRADE\n\nS\n- Topsun Pikachu 25 (3 spare, Near mint)\n\nOther items\n- Mew, No. 7/9\n\nLOOKING FOR\n\nS\n- Eevee (most wanted)\n- Ditto\n')
  assert(!/11111|22222|33333|SECRET|2024|x\.jpg/.test(JSON.stringify(t))); assert.equal(C.tradeText(C.trade([]), 'T'), 'T\n')
}
console.log('ok')
