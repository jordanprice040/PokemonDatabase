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
console.log('ok')
