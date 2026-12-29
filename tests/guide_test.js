// node tests/guide_test.js [rows.json]   (tests/test_guide.py runs it, with the whole catalogue as rows.json)
const assert = require('assert'), fs = require('fs'), C = require('../web/core.js'); global.Core = C
const V = require('../web/guide.js')
const it = (id, o = {}) => ({ id, title: id, dex: [6], kind: 'Cards', line: 'L', set: 'S', lang: null, number: null, more: {}, ...o }), ids = r => r.map(x => (x.i || x).id).join('')
const a = it('a', { number: '6', more: { back: 'blue' } }), b = it('b', { number: '6', more: { back: 'green' } }), c = it('c', { more: { back: 'blue', number: 'none' } }), d = it('d', { number: '6' }), all = [a, b, c, d]
const is = (f, v) => ({ f, how: 'is', v }), other = f => ({ f, how: 'other' }), skip = f => ({ f, how: 'skip' }), run = (...x) => { const r = V.left(all, x); return [ids(r), V.verdict(r, x)] }
assert.equal(run(is('back', 'blue'))[0], 'acd')                                       // d's back isn't recorded, so it stays, after those that fit
assert.deepEqual(V.left(all, [is('back', 'blue')]).map(r => r.gaps), [[], [], ['back']])
assert.equal(run(other('back'))[0], 'd'); assert.equal(run(other('back'))[1].state, 'open')      // one left, but only because nothing is known about it
assert.equal(run(is('number', V.NONE))[0], 'c'); assert.equal(run(is('number', V.NONE))[1].state, 'one')      // no number is a fact, an unknown number isn't
{ const [l, v] = run(is('back', 'blue'), is('number', '6')); assert.equal(l, 'ad'); assert.equal(v.state, 'likely'); assert.equal(ids(v.sure), 'a') }
{ const [l, v] = run(skip('back'), is('number', '6')); assert.equal(l, 'abd'); assert.equal(v.state, 'open'); assert.deepEqual(v.settle, ['back']) }      // says what would settle it
assert.equal(V.same('number', '004/102', '4'), true); assert.equal(V.same('number', '4/102', '4/82'), false); assert.equal(V.same('number', V.NONE, '4'), false)
assert.equal(run(is('back', 'red'))[0], 'd'); assert.equal(run(is('dex', 7))[1].state, 'none'); assert.equal(V.next(V.left(all, []), [skip('back'), skip('number')]), null)
assert.equal(V.next(V.left([a, it('e', { line: 'M' })], []), []), 'line')                 // the line comes before any detail
assert.equal(V.next(V.left([a, it('e', { number: '6', more: { back: 'blue' }, set: 'T' })], []), []), 'set')
assert.deepEqual([...C.progress(all, i => i.id === 'a' ? 'owned' : 'wanted', 'line')], [['L', { have: 1, all: 4 }]])

{ V.reprints.add('R'); const r = it('r', { number: 'CC002', set: 'R' }), x = [is('number', '6')], rows = V.left([a, r], x); assert.equal(ids(rows), 'ar'); assert.deepEqual(rows[1].gaps, ['number']); assert.equal(V.verdict(rows, x).state, 'likely'); V.reprints.clear() }      // a reprint carries the original's number, so a number never rules it out

if (process.argv[2]) {
  for (const s of JSON.parse(fs.readFileSync(__dirname + '/../data/guides.json', 'utf8')).reprints.sets) V.reprints.add(s)
  // Someone who answers truthfully must never lose the item they hold, whatever they skip, and must never be told it's another one.
  const items = C.unpack(JSON.parse(fs.readFileSync(process.argv[2], 'utf8'))), by = new Map, tell = { one: 0, likely: 0, open: 0 }; let steps = 0, tried = 0
  for (const i of items) { const k = (i.dex[0] || 0) + '|' + i.line; by.set(k, [...(by.get(k) || []), i]) }
  for (let n = 0; n < items.length; n += 97) for (const lazy of [0, 3]) {
    const t = items[n], pool = by.get((t.dex[0] || 0) + '|' + t.line), ans = [is('line', t.line)]; let rows = V.left(pool, ans), f, q = 0
    while (f = V.next(rows, ans)) { assert(++q < 12, t.id); const v = V.value(t, f); ans.push(v === null || lazy && q % lazy === 0 ? skip(f) : is(f, v)); rows = V.left(pool, ans); assert(rows.some(r => r.i === t && !r.gaps.length), `${t.id} was lost at ${f}`) }
    const v = V.verdict(rows, ans); if (v.state === 'one' || v.state === 'likely') assert.equal(v.sure[0], t); if (!lazy) { tell[v.state]++; steps += q; tried++ }
  }
  console.log(JSON.stringify({ tried, questions: +(steps / tried).toFixed(1), ...tell }))
}
