// node tests/clues_test.js   What the Scan page makes of lines read from a photo. tests/test_site.py runs it.
const assert = require('assert'), Core = require('../web/core.js'), Clues = require('../web/clues.js')
const names = Array(151).fill('x').map((_, i) => 'None' + i), ja = names.map(() => 'ヌヌヌヌヌヌヌヌヌ'), put = (d, e, j) => { names[d - 1] = e; ja[d - 1] = j }
put(4, 'Charmander', 'ヒトカゲ'); put(5, 'Charmeleon', 'リザード'); put(6, 'Charizard', 'リザードン'); put(25, 'Pikachu', 'ピカチュウ'); put(122, 'Mr. Mime', 'バリヤード'); put(150, 'Mewtwo', 'ミュウツー'); put(151, 'Mew', 'ミュウ')
const c = { names, names_ja: ja }, mk = (id, title, dex, number, set, lang, year) => Core.make({ id, title, dex: [].concat(dex), number, set, lang, year, kind: 'Cards' }, c)
const items = [mk('a', 'Charizard 4/102, Base Set (holo)', 6, '4/102', 'Base Set (1999)', 'English', 1999), mk('b', 'Charizard 6/110, Legendary', 6, '6/110', 'Legendary', 'English', 2002), mk('p', 'Topsun Pikachu 25', 25, '25', 'Topsun', 'Japanese', 1997), mk('q', 'Meiji Pikachu', 25, null, 'Meiji', 'Japanese', 1998), mk('m', 'Mewtwo 10/102, Base Set', 150, '10/102', 'Base Set (1999)', 'English', 1999), mk('w', 'Mew 151', 151, '151', 'Topsun', 'Japanese', 1997)]
const L = (...t) => t.map(x => typeof x === 'string' ? { text: x, h: 20, sure: .95 } : { sure: .95, ...x }), read = (...t) => Clues.read(L(...t), names, ja), dex = (...t) => [...read(...t).poke.keys()].sort((a, b) => a - b), top = (...t) => Clues.rank(items, read(...t)).map(h => h.item.id)
// Names: whole, a letter misread, split by spaces, backwards, and not the shorter name inside a longer one.
assert.deepEqual(dex('ピカチュウ'), [25]); assert.deepEqual(dex('ビカチュウ'), [25]); assert.deepEqual(dex('リザードン'), [6]); assert.deepEqual(dex('リザード'), [5]); assert.deepEqual(dex('ミュウツー'), [150]); assert.deepEqual(dex('ミュウ'), [151]); assert.deepEqual(dex('ウュチカピ'), [25])
assert.deepEqual(dex('Charizard'), [6]); assert.deepEqual(dex('Charizrd'), [6]); assert.deepEqual(dex('Mr.Mime'), [122]); assert.deepEqual(dex('Mewtwo'), [150]); assert.deepEqual(dex('Mew'), [151]); assert.deepEqual(dex('homework'), []); assert.deepEqual(dex(''), [])
{ const p = read({ text: 'Charizard', h: 40 }, { text: 'Evolves from Charmeleon', h: 15 }).poke; assert(p.get(6) > 2 * p.get(5)) }
// Numbers: a fraction counts most. HP, years and damage are not card numbers.
const nums = (...t) => Object.fromEntries(read(...t).numbers); assert.deepEqual(nums('4/102'), { '4/102': 3 }); assert.deepEqual(nums('043/PCG-P'), { '043/PCG-P': 3 }); assert.deepEqual(nums('No.025'), { 25: 2 }); assert.deepEqual(nums('HP120'), {}); assert.deepEqual(nums('1997'), {}); assert.deepEqual(nums('SM162'), { SM162: 2 }); assert.deepEqual(nums('0.4メートル'), {})
assert.equal(read('©1995, 1999 Nintendo').year, 1999); assert.equal(read('ねずみポケモン').lang, 'Japanese')
// The entry that shares most comes first, and nothing at all is offered when nothing was read.
assert.equal(top('Charizard', '4/102')[0], 'a'); assert.equal(top('Charizard', '6/110')[0], 'b'); assert.equal(top('ピカチュウ', 'No.025')[0], 'p'); assert.equal(top('ピカチュウ', '明治')[0], 'q'); assert.equal(top('10/102')[0], 'm'); assert.deepEqual(top(), []); assert.deepEqual(top('zzz'), [])
assert(Clues.rank(items, read('Charizard', '4/102'))[0].same.includes('number')); console.log('ok')
