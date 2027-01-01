// node tests/store_test.js < steps.json   tests/test_site.py sends the same steps through finder/profiles.py and compares the answers.
const Store = require('../web/store.js'), Catalogue = require('../web/catalogue.js'), assert = require('assert')
const { titles, kinds, dexes, steps, backup, facts, parts, names, moved, follow, photos = [] } = JSON.parse(require('fs').readFileSync(0, 'utf8'))
const ctx = { title: id => Object.hasOwn(titles, id) ? titles[id] : undefined, kinds, dexes, hasPhoto: n => photos.includes(n), moved }

let p = follow?.[0] || Store.fresh({ name: 'My collection' }); const out = []
for (const [path, body] of steps) { try { p = Store.change(p, path, body, ctx); out.push(structuredClone(p)) } catch (e) { out.push(e.message) } }

const c = backup && Store.readBackup(backup, ctx)
// Bringing a backup in never replaces anything.
if (c) {
  const a = c.profiles.find(x => Object.keys(x.owned).length), blank = Store.fresh({ name: 'My collection' }), changed = { ...a, name: 'Changed' }
  assert.deepEqual(Store.combine([blank], [a]), { add: [a], drop: [blank.id], already: 0 }); assert.deepEqual(Store.combine([a], [a]), { add: [], drop: [], already: 1 })
  const twice = Store.combine([changed, ...Store.combine([changed], [a]).add], [a]); assert.deepEqual([twice.add.length, twice.already], [0, 1])       // the same file again adds nothing
  const worded = structuredClone(a); for (const r of Object.values(worded.owned)) r.title = 'A corrected title'; assert.equal(Store.combine([worded], [a]).already, 1)
  const r = Store.combine([changed], [a]); assert(r.add[0].id !== a.id && r.add[0].name.endsWith('(imported)') && !r.drop.length)
  const f = JSON.parse(backup), no = (m, x) => assert.throws(() => Store.readBackup(typeof x === 'string' ? x : JSON.stringify(x), ctx), m)
  no(/not a backup/, 'nonsense'); no(/not a backup/, { profiles: [] }); no(/newer version/, { ...f, version: 2 }); no(/damaged/, { ...f, photos: { '../x.jpg': '/9g=' } }); no(/damaged/, { ...f, photos: { ['0'.repeat(32) + '.jpg']: btoa('<svg>') } })
  for (const bad of [{ colour: 'red"><img>' }, { binders: [{ name: 'x', id: '"><img>' }] }, { owned: { x: { qty: 'many' } } }, { custom: { '<b>': { title: 'x' } } }]) no(/./, { ...f, profiles: [{ ...f.profiles[0], ...bad }] })
  // A photo an item names has to be in the file, whatever is saved here under that name.
  const gone = (...refs) => JSON.stringify({ ...f, lost: [], photos: {}, profiles: refs.map(photo => ({ ...f.profiles[0], name: 'Second', owned: { x: { title: 'A card', photo } } })) }), here = { ...ctx, hasPhoto: () => true }
  for (const ref of ['a'.repeat(32) + '.jpg', '../../app.py', 5, ['x'], { x: 1 }]) assert.throws(() => Store.readBackup(gone(ref), here), e => e.code === 'missing-photos' && /photo of "A card" in "Second" is not in the file\. Nothing was brought in/.test(e.message))
  assert.throws(() => Store.readBackup(gone('x', 'y'), here), /and 1 more photo is not/); assert.throws(() => Store.readBackup(gone('x', 'y', 'z'), here), /and 2 more photos are not/)
  const rest = Store.readBackup(gone('a'.repeat(32) + '.jpg', null), here, null, true); assert.deepEqual([rest.lost, ...rest.profiles.map(p => p.owned.x.photo)], [1, null, null])
  const newer = Store.readBackup(JSON.stringify({ ...f, profiles: [{ ...f.profiles[0], theme: 'dark' }] }), ctx).profiles[0]; assert.equal(newer.theme, 'dark')      // kept for a newer version
}
const m = parts && Catalogue.merge(parts, names)
process.stdout.write(JSON.stringify({ followed: follow && follow.map(p => Store.follow(p, ctx)), out, brought: c && c.profiles, photos: c && [...c.photos].map(([n, b]) => [n, b.length]), item: facts && Catalogue.item(facts[0], facts[1]), catalog: m && m.catalog, where_all: m && Object.fromEntries(m.where), where: m && Object.fromEntries([...m.where].slice(-1)) }))
