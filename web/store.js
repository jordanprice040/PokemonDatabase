// Saves profiles on the person's own device. It answers the same calls as finder/profiles.py, with the same checks and messages,
// and tests/test_site.py runs both side by side. Profiles are plain data here; Store.open keeps them in the browser's IndexedDB.
const Store = (() => {
  const COLOURS = ['blue', 'red', 'green', 'gold', 'violet', 'slate', 'teal', 'pink', 'brown', 'black'], SORTS = ['hand', 'dex', 'pokemon', 'name', 'number', 'year', 'kind', 'set', 'added'], CURRENCIES = ['JPY', 'USD', 'EUR', 'GBP'], COLS = { 4: 2, 9: 3, 12: 4 }
  const LOOK = { pattern: ['plain', 'dots', 'stripes', 'checks', 'rings', 'band'], cover: ['fan', 'one', 'title'], paper: ['auto', 'white', 'cream', 'black', 'tint'], pocket: ['soft', 'line', 'none'] }      // the first of each is the default
  const ID = /^[0-9a-f]{10}$/, OWN = /^own-[0-9a-f]{10}$/, PHOTO = /^[0-9a-f]{32}\.jpg$/, MAX = 10000, ASKED = /^[a-z0-9][a-z0-9-]{0,79}$/, FORMAT = 'collection-backup'
  const fail = m => { throw Error(m) }, obj = x => x && typeof x === 'object' && !Array.isArray(x) ? x : {}, none = v => v === null || v === undefined || v === ''
  const text = (d, k, n) => [...String(d[k] || '').trim()].slice(0, n).join('')
  const list = (d, k, n, most = 50) => [...new Set((Array.isArray(d[k]) ? d[k] : [d[k]]).filter(x => !none(x) && x !== false && typeof x !== 'object').map(x => [...String(x).trim()].slice(0, n).join('')))].slice(0, most)
  const pick = (v, ok, what) => ok.includes(v) ? v : fail(`Unknown ${what}.`)
  const int = (v, lo, hi, what) => { if (none(v)) return null; if (!/^\s*[+-]?\d+\s*$/.test(String(v))) fail(`The ${what} must be a whole number.`); v = +v; return v >= lo && v <= hi ? v : fail(`The ${what} must be from ${lo} to ${hi}.`) }
  const money = (d, k, what) => { if (none(d[k])) return null; const v = String(d[k]).trim() ? +d[k] : NaN; if (Number.isNaN(v)) fail(`The ${what} must be a number.`); return Number.isFinite(v) && v >= 0 ? v : fail(`The ${what} must be zero or more.`) }
  const today = () => { const d = new Date; return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` }
  const day = (d, k) => { const v = d[k]; if (!v) return null; const t = new Date(v + 'T00:00:00Z'); if (!/^\d{4}-\d\d-\d\d$/.test(v) || Number.isNaN(+t) || t.toISOString().slice(0, 10) !== v) fail('The date must look like 2026-01-31.'); return v <= today() ? v : fail('The date is in the future.') }
  const hex = n => { const b = crypto.getRandomValues(new Uint8Array(n / 2)); return [...b].map(x => x.toString(16).padStart(2, '0')).join('') }
  // A field this version doesn't know may come from a newer one, so it is kept as it is. It has to be small, and it never replaces a checked field.
  const extra = (d, known) => Object.fromEntries(Object.entries(d).filter(([k, v]) => !known.includes(k) && /^[a-z][a-z0-9_]{0,39}$/i.test(k) && !(k in Object.prototype) && v !== undefined && JSON.stringify(v).length <= 100000))

  // What to save when a window that last saw was wants next, and now is what is saved, as _merge in finder/profiles.py does. What that window left alone stays as it is now.
  // When both changed the same thing nothing is saved, unless over says the new one was typed in just now. exact: now must be just what the window saw.
  const CHANGED = 'That was changed in the meantime, so nothing was saved here. Check it and try again.'
  const alike = (a, b) => a && b && typeof a === 'object' && typeof b === 'object' && !Array.isArray(a) && !Array.isArray(b) ? [...new Set([...Object.keys(a), ...Object.keys(b)])].every(k => k === 'title' || alike(at(a, k), at(b, k))) : none(a) && none(b) || same(a, b)
  function merge(now, was, next, over = false, exact = false) {
    if (alike(was, next)) return now
    if (!(now && was && next)) return alike(now, was) ? next : fail(CHANGED)
    if (exact && !alike(now, was)) fail(CHANGED)
    const out = { ...now }
    for (const k of new Set([now, was, next].flatMap(Object.keys))) {
      const [a, b, c] = [now, was, next].map(r => at(r, k)); if (k === 'title' || alike(c, b)) continue
      if (!over && !alike(a, b) && !alike(a, c)) fail(CHANGED); out[k] = c
    }
    return out
  }

  // ctx: title(id) of a catalogue entry or undefined, moved (merged entries, old id to new), kinds, dexes, hasPhoto(name)
  const pictured = (d, ctx) => PHOTO.test(d.photo || '') && ctx.hasPhoto(d.photo) ? d.photo : null, withPhoto = p => [p.owned, p.wanted].flatMap(r => Object.values(r || {}))       // every record that can have a photo
  const owned = (d, ctx) => ({ ...extra(d, ['title', 'added', 'item']), qty: int(d.qty, 1, 9999, 'number of copies') || 1, keep: int(d.keep, 1, 9999, 'number of copies to keep') || 1, condition: text(d, 'condition', 60), paid: money(d, 'paid', 'price'), value: money(d, 'value', 'estimate'), currency: pick(d.currency || 'JPY', CURRENCIES, 'currency'), acquired: day(d, 'acquired'), note: text(d, 'note', 1000), photo: pictured(d, ctx) })
  // photo is only there when there is one, so a wish saved before wishes could have photos still equals its own backup.
  const wanted = (d, ctx) => ({ ...extra(d, ['title', 'added', 'item', 'photo']), ...(pictured(d, ctx) ? { photo: d.photo } : {}), priority: pick(d.priority || 'normal', ['high', 'normal', 'low'], 'priority'), most: money(d, 'most', 'price'), currency: pick(d.currency || 'JPY', CURRENCIES, 'currency'), note: text(d, 'note', 1000) })
  function custom(d, ctx) {
    d = obj(d); const r = { ...extra(d, []), title: text(d, 'title', 300), kind: pick(d.kind || 'Other items', ctx.kinds, 'product type'), line: text(d, 'line', 60), set: text(d, 'set', 200), number: text(d, 'number', 60), year: int(d.year, 1990, new Date().getFullYear() + 1, 'year'), lang: text(d, 'lang', 40), note: text(d, 'note', 1000), dex: [...(Array.isArray(d.dex) ? d.dex : [])].slice(0, 20).map(x => int(x, 1, ctx.dexes, 'Pokédex number')) }
    return r.title ? r : fail('Give the item a name.')
  }
  // Follows entries that were merged into another, as finder/merged.py does. Nothing is ever dropped: when both are saved and their details differ, both records stay, the old one under its old id.
  function join(k, a, b) {
    const rest = ({ title, added, qty, keep, priority, ...r }) => Object.fromEntries(Object.entries(r).filter(([, v]) => !none(v))); if (!same(rest(a), rest(b)) || k === 'owned' && ['photo', 'paid', 'value'].some(x => !none(a[x]))) return null
    const safe = r => Math.min(r.qty || 1, r.keep || 1), first = a.added < b.added ? a.added : b.added, P = ['high', 'normal', 'low'], qty = (a.qty || 1) + (b.qty || 1)
    return k === 'wanted' ? { ...a, added: first, priority: P[Math.min(P.indexOf(a.priority), P.indexOf(b.priority))] } : qty > 9999 ? null : { ...a, added: first, qty, keep: safe(a) + safe(b) }        // the copies that were spare before are the ones that are spare now
  }
  function follow(p, { moved, title }) {
    if (!moved || !Object.keys(moved).length) return p; p = { ...p }
    for (const k of ['owned', 'wanted']) {
      const was = { ...p[k] }, out = {}
      for (const i of Object.keys(was)) {
        const to = at(moved, i); if (!to) { out[i] = was[i]; continue }
        const there = has(out, to) ? out : has(was, to) ? was : null, r = there ? join(k, there[to], was[i]) : was[i]
        if (!r) out[i] = was[i]; else if (there) there[to] = r; else out[to] = { ...r, title: title(to) ?? r.title }
      }
      p[k] = out
    }
    const now = i => has(p.owned, i) || has(p.wanted, i) ? i : at(moved, i) || i
    p.binders = p.binders.map(b => {
      const have = new Set(b.slots.filter(i => i && now(i) === i)), slots = b.slots.map(i => { const to = i && now(i); if (to === i) return i; if (have.has(to)) return null; have.add(to); return to })       // an item that already has a pocket here leaves this one empty, so the others stay where they are
      while (slots.length && !slots[slots.length - 1]) slots.pop()
      return { ...b, slots, ...(b.picks ? { picks: Object.fromEntries(Object.entries(b.picks).map(([d, i]) => [d, now(i)])) } : {}), ...(b.look?.front ? { look: { ...b.look, front: now(b.look.front) } } : {}) }
    })
    return p
  }
  const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k), at = (o, k) => has(o, k) ? o[k] : undefined
  function mark(p, d, ctx) {
    const id = String(d.item); if (d.was) d = { ...d, ...Object.fromEntries(['owned', 'wanted'].map(k => [k, merge(at(p[k], id), d.was[k], d[k], !!d.over, !!d.exact)])) }
    const old = { ...at(p.wanted, id), ...at(p.owned, id) }; if (at(ctx.moved || {}, id) && !Object.keys(old).length) old.title = text(obj(d.owned || d.wanted), 'title', 300) || id       // undoing the removal of a record that had stayed under its old id
    const own = at(p.custom, id), known = ctx.title(id), set = k => d[k] !== null && d[k] !== undefined
    if (known === undefined && !own && !Object.keys(old).length && (set('owned') || set('wanted')) || id in Object.prototype) fail('Unknown item.')
    const title = known ?? (own ? own.title : [...String(old.title ?? id)].slice(0, 300).join(''))
    for (const [k, clean] of [['owned', owned], ['wanted', wanted]]) if (set(k)) { const r = clean(obj(d[k]), { ...ctx, hasPhoto: n => n === old.photo || ctx.hasPhoto(n) }); p[k][id] = { title, added: day(d[k], 'added') || today(), ...r } } else delete p[k][id]
  }
  // An answer to one question under "For your review". It is only kept here: the catalogue never reads it.
  const review = (id, d) => ({ ...extra(d, ['id', 'profile']), name: text(d, 'name', 300), answer: pick(typeof id === 'string' && ASKED.test(id) ? d.answer || '' : fail('Unknown question.'), ['', 'own', 'skip'], 'answer'), note: text(d, 'note', 1000), on: day(d, 'on') || today() })
  const answers = (p, all) => { const n = Object.keys(all).length; if (n > 1000) fail('Unknown question.'); if (n) p.reviews = all; else delete p.reviews }       // a profile without answers stays as it was before there were any
  const look = d => { d = obj(d); return { ...extra(d, []), ...Object.fromEntries(Object.entries(LOOK).map(([k, v]) => [k, pick(d[k] || v[0], v, 'binder design')])), front: text(d, 'front', 200) || null, names: !!d.names, note: text(d, 'note', 120) } }
  function binder(b, dexes) {
    const dex = v => int(v, 1, dexes, 'Pokédex number')
    b = obj(b); const name = text(b, 'name', 60), r = obj(b.rule); if (!name) fail('Give the binder a name.'); if (b.id && !ID.test(String(b.id))) fail('Unknown binder.')
    const slots = (Array.isArray(b.slots) ? b.slots : []).slice(0, 20000).map(s => none(s) ? null : String(s).slice(0, 200)), used = slots.filter(Boolean); if (new Set(used).size !== used.length) fail('An item can only be in one pocket of a binder.')
    while (slots.length && slots[slots.length - 1] === null) slots.pop()
    const pockets = int(b.pockets, 1, 36, 'number of pockets') || 9, cols = int(b.cols, 1, 6, 'number of columns') || COLS[pockets]; if (!cols || pockets % cols || pockets / cols > 6) fail('A page can have up to 6 rows of 6 pockets.')
    return { ...extra(b, []), id: b.id || hex(10), name, colour: pick(b.colour || COLOURS[0], COLOURS, 'colour'), pockets, cols, fill: pick(b.fill || 'auto', ['auto', 'hand', 'dex'], 'way to fill a binder'), sort: pick(b.sort || 'dex', SORTS, 'order'), desc: !!b.desc, breaks: !!b.breaks, wanted: !!b.wanted, missing: !!b.missing,
      picks: Object.fromEntries(Object.entries(obj(b.picks)).filter(([, v]) => v).map(([k, v]) => [dex(k), [...String(v)].slice(0, 200).join('')])),
      rule: { ...extra(r, []), kind: list(r, 'kind', 60), line: list(r, 'line', 60), set: list(r, 'set', 300), lang: list(r, 'lang', 40), q: text(r, 'q', 200), spare: !!r.spare, dex: list(r, 'dex', 5, dexes).map(dex), dex_from: dex(r.dex_from), dex_to: dex(r.dex_to), year_from: int(r.year_from, 1990, 2100, 'year'), year_to: int(r.year_to, 1990, 2100, 'year') }, look: look(b.look), slots }
  }
  const putBinder = (p, d, ctx) => { const i = p.binders.findIndex(x => x.id === obj(d.binder).id), b = binder(d.was ? merge(p.binders[i], d.was, d.binder) : d.binder, ctx.dexes); i < 0 ? p.binders.push(b) : p.binders[i] = b }
  const named = d => { const colour = pick(d.colour || COLOURS[0], COLOURS, 'colour'), name = text(d, 'name', 60); return name ? { name, colour } : fail('Give the profile a name.') }
  const fresh = d => ({ id: hex(10), created: today(), ...named(d), owned: {}, wanted: {}, custom: {}, binders: [] })

  // One change to one profile. Returns a new profile, or throws and leaves the old one alone.
  function change(was, path, d, ctx) {
    const p = structuredClone(was); p.custom ||= {}
    if (path === '/api/mark') return change(p, '/api/marks', { marks: [d] }, ctx)
    if (path === '/api/marks') {
      const marks = d.marks || [], own = Object.entries(d.custom || {}); if (marks.length > MAX || Object.keys(p.custom).length + own.length > MAX) fail('Add up to 10,000 items at a time.')
      for (const [id, c] of own) { if (!OWN.test(id)) fail('Unknown item.'); if (c !== null) p.custom[id] = custom(c, ctx) }
      for (const m of marks) mark(p, m, ctx)
      for (const b of d.binders || []) putBinder(p, b, ctx)
      for (const [id, c] of own) if (c === null) for (const k of ['custom', 'owned', 'wanted']) delete p[k][id]
      return follow(p, ctx)
    } else if (path === '/api/binder') putBinder(p, d, ctx)
    else if (path === '/api/binder/remove') p.binders = p.binders.filter(b => b.id !== d.id)
    else if (path === '/api/review') { const { [d.id]: _, ...rest } = p.reviews || {}, had = at(p.reviews || {}, d.id), r = review(d.id, d.was && had ? { ...merge(had, d.was, { name: d.name, answer: d.answer, note: d.note }, true), on: d.on } : d); answers(p, r.answer || r.note ? { ...rest, [d.id]: r } : rest) }
    else if (path === '/api/profile') Object.assign(p, named(d))
    else fail('Unknown request')
    return p
  }

  // Walks a JPEG from its first marker to its last, as finder/photos.py does. A file cut short, or only named .jpg, has no size, no picture data or no end.
  function whole(b) {
    const n = b.length; let at = 2, size = false, data = false; if (b[0] !== 0xff || b[1] !== 0xd8) return false
    while (at + 1 < n) {
      if (b[at] !== 0xff) return false
      while (at < n && b[at] === 0xff) at++
      if (at >= n) return false
      const m = b[at++]; if (m === 0xd9) return size && data
      if (m === 1 || m >= 0xd0 && m <= 0xd7) continue
      if (at + 2 > n) return false
      const length = b[at] << 8 | b[at + 1]; if (length < 2 || at + length > n) return false
      if (m >= 0xc0 && m <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(m)) { if (length < 8) return false; const area = (b[at + 3] << 8 | b[at + 4]) * (b[at + 5] << 8 | b[at + 6]); size = area > 0 && area <= 6e7; if (!size) return false }
      at += length
      if (m === 0xda) { if (!size) return false; data = true; while (at + 1 < n && !(b[at] === 0xff && b[at + 1] !== 0 && !(b[at + 1] >= 0xd0 && b[at + 1] <= 0xd7))) at++ }
    }
    return false
  }
  const DAY = 864e5, bytes = s => Uint8Array.from(s, c => c.charCodeAt(0)), BROKEN = 'A photo in that backup is damaged. Nothing was brought in.'

  // A backup is a file from outside, so every part of it goes through the same checks as something typed in.
  // got: photos already taken out of the file by unpack(), as a Map of name to Blob.
  // Every photo an item names has to be in the file itself: a photo here with the same name can be another picture. without brings the rest in without them, and only when someone asks for that.
  function readBackup(raw, ctx, got, without = false) {
    let f; try { f = JSON.parse(raw) } catch { fail('That file is not a backup from this app.') }
    if (obj(f).format !== FORMAT || !Array.isArray(f.profiles)) fail('That file is not a backup from this app.'); if (f.version !== 1) fail('That backup is from a newer version. Update the app and try again.')
    const photos = new Map; for (const [n, b] of Object.entries(obj(f.photos))) { if (b === '' && got?.has(n)) { photos.set(n, got.get(n)); continue } let s; try { s = bytes(atob(b)) } catch { s = [] } if (!PHOTO.test(n) || !whole(s)) fail(BROKEN); photos.set(n, s) }
    const gone = f.profiles.flatMap(x => ['owned', 'wanted'].flatMap(k => Object.entries(obj(obj(x)[k]))).filter(([, r]) => obj(r).photo && !(typeof r.photo === 'string' && photos.has(r.photo))).map(([id, r]) => [text(obj(x), 'name', 60), text(r, 'title', 300) || id.slice(0, 200)]))
    if (gone.length && !without) throw Object.assign(Error(`That backup is incomplete: the photo of "${gone[0][1]}" in "${gone[0][0]}"${gone.length > 1 ? ` and ${gone.length - 1} more ${gone.length === 2 ? 'photo is' : 'photos are'}` : ' is'} not in the file. Nothing was brought in. If you still have the collection it was made from, make a new backup there.`), { code: 'missing-photos' })
    const c = { ...ctx, hasPhoto: n => photos.has(n) }, lost = gone.length + (Array.isArray(f.lost) ? f.lost.length : 0)
    const profiles = f.profiles.map(x => {
      x = obj(x); const p = { ...extra(x, []), ...fresh(x), id: ID.test(x.id) ? x.id : hex(10) }; try { p.created = day(x, 'created') || today() } catch { p.created = today() }
      for (const [id, d] of Object.entries(obj(x.custom))) { if (!OWN.test(id)) fail('Unknown item.'); p.custom[id] = custom(d, c) }
      for (const [k, clean] of [['owned', owned], ['wanted', wanted]]) for (const [id, r] of Object.entries(obj(x[k]))) { if (id.length > 200 || id in Object.prototype) fail('Unknown item.'); const d = obj(r); p[k][id] = { title: c.title(id) ?? (text(d, 'title', 300) || id), added: day(d, 'added') || today(), ...clean(d, c) } }
      answers(p, Object.fromEntries(Object.entries(obj(x.reviews)).map(([id, r]) => [id, review(id, obj(r))])))
      p.binders = (Array.isArray(x.binders) ? x.binders : []).map(b => binder(b, c.dexes)); if (new Set(p.binders.map(b => b.id)).size !== p.binders.length) fail('Unknown binder.'); return follow(p, ctx)
    })
    return { profiles, photos, lost }
  }
  // Reads a backup a piece at a time and takes each photo out as it goes by. A file with a few thousand photos is too long to hold as one text.
  const ENTRY = /"([0-9a-f]{32}\.jpg)"(\s*:\s*)"([A-Za-z0-9+/]+={0,2})"/g, PART = /"[0-9a-f]{32}\.jpg"\s*:\s*"[A-Za-z0-9+/]*={0,2}$/
  async function unpack(file, piece = 4e6) {
    const read = new TextDecoder, got = new Map, done = []; let text = ''
    for (let at = 0; at < file.size; at += piece) {
      text += read.decode(await file.slice(at, at + piece).arrayBuffer(), { stream: true })
      text = text.replace(ENTRY, (all, n, colon, b) => { let s; try { s = bytes(atob(b)) } catch { return all } if (!whole(s)) return all; got.set(n, new Blob([s], { type: 'image/jpeg' })); return `"${n}"${colon}""` })
      const cut = PART.exec(text)?.index ?? Math.max(0, text.length - 100); done.push(text.slice(0, cut)); text = text.slice(cut)        // the start of a photo stays until the rest of it has been read
    }
    return { raw: done.join('') + text + read.decode(), got }
  }
  // A photo whose name is taken here by a different picture gets a new one, made from the picture itself, so the same backup brought in twice lands on the same name.
  // taken(name) gives the bytes saved here under a name, or undefined. Changes profiles, and returns the photos under the names they will have.
  async function settle({ profiles, photos }, taken) {
    const alike = (a, b) => a.length === b.length && a.every((x, i) => x === b[i]), out = new Map, renamed = {}
    for (const [n, p] of photos) {
      const b = p instanceof Blob ? new Uint8Array(await p.arrayBuffer()) : p; let name = n, k = 0, there
      while ((there = await taken(name)) && !alike(there, b)) { const salted = new Uint8Array(b.length + k); salted.set(b); salted.fill(46, b.length); name = [...new Uint8Array(await crypto.subtle.digest('SHA-256', salted))].map(x => x.toString(16).padStart(2, '0')).join('').slice(0, 32) + '.jpg'; k++ }
      out.set(name, p); if (name !== n) renamed[n] = name
    }
    for (const p of profiles) for (const r of withPhoto(p)) if (r.photo && Object.hasOwn(renamed, r.photo)) r.photo = renamed[r.photo]
    return { profiles, photos: out }
  }
  const blank = p => ![p.owned, p.wanted, p.custom || {}, p.reviews || {}].some(x => Object.keys(x).length) && !p.binders.length
  const same = (a, b) => { const s = x => Array.isArray(x) ? x.map(s) : x && typeof x === 'object' ? Object.fromEntries(Object.keys(x).sort().map(k => [k, s(x[k])])) : x; return JSON.stringify(s(a)) === JSON.stringify(s(b)) }
  // What makes two copies of a profile the same one: not its id, nor how the catalogue words an item's title, which can be corrected.
  const bare = p => { const cut = o => Object.fromEntries(Object.entries(o).map(([k, { title, ...r }]) => [k, r])); return { ...p, id: 0, custom: p.custom || {}, owned: cut(p.owned), wanted: cut(p.wanted) } }
  // Nothing already on the device is replaced. A profile that differs from the one here comes in beside it.
  function combine(here, coming) {
    const add = [], drop = []; let already = 0
    for (const p of coming) {
      const beside = [...p.name].slice(0, 49).join('') + ' (imported)', seen = [...here, ...add], h = seen.find(x => x.id === p.id)
      if ([h, ...seen.filter(x => x.name === beside)].some(x => x && (same(bare(x), bare(p)) || same(bare(x), bare({ ...p, name: beside }))))) already++; else add.push(h ? { ...p, id: hex(10), name: beside } : p)
    }
    if (add.length && here.length === 1 && blank(here[0])) drop.push(here[0].id)
    return { add, drop, already }
  }

  // ---- in the browser ------------------------------------------------------------------------------
  const req = r => new Promise((y, n) => { r.onsuccess = () => y(r.result); r.onerror = () => n(r.error) })
  async function shrink(url) {
    let im; try { im = await createImageBitmap(await (await fetch(url)).blob()) } catch { fail('One of the photos could not be opened. Save it as JPEG or PNG and try again.') }
    const s = Math.min(1, 1000 / Math.max(im.width, im.height)), c = Object.assign(document.createElement('canvas'), { width: Math.max(1, Math.round(im.width * s)), height: Math.max(1, Math.round(im.height * s)) }), g = c.getContext('2d')
    g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(im, 0, 0, c.width, c.height); return new Promise((y, n) => c.toBlob(b => b ? y(b) : n(Error('That photo could not be saved.')), 'image/jpeg', .88))      // drawing it again drops the location and camera details
  }
  async function open(about, onChange = () => { }, onOutside = () => { }) {
    const o = indexedDB.open('collection', 1); o.onupgradeneeded = () => { o.result.createObjectStore('profiles', { keyPath: 'id' }); o.result.createObjectStore('photos'); o.result.createObjectStore('meta') }
    let db = await req(o).catch(() => fail('This browser is not letting the site save anything. Private windows often do that.')); const urls = new Map, ctx = { ...about, hasPhoto: n => urls.has(n) }, hold = () => { const mine = db; db.onversionchange = () => mine.close(); db.onclose = () => { if (db === mine) db = null } }; hold()
    // A phone can drop the connection while the page is in the background, so it is opened again when that happens.
    async function begin(write) {
      const start = () => db.transaction(['profiles', 'photos', 'meta'], write ? 'readwrite' : 'readonly')
      try { if (db) return start() } catch (e) { if (e.name !== 'InvalidStateError') throw e }
      db = await req(indexedDB.open('collection', 1)).catch(() => fail('The connection to your saved collection was lost. Reload the page and try again.')); hold(); return start()
    }
    // Reading and writing happen in one transaction, so two open tabs can't overwrite each other's changes.
    async function tx(work, write = true) {
      const t = await begin(write), done = new Promise((y, n) => { t.oncomplete = y; t.onabort = () => n(t.error?.name === 'QuotaExceededError' ? Error('This device is out of space, so that was not saved.') : Error('That was not saved.' + (t.error?.message ? ` The browser said: ${t.error.message}` : ''))) }); done.catch(() => { })
      const s = n => t.objectStore(n); let r; try { r = await work(s) } catch (e) { try { t.abort() } catch { } if (e instanceof DOMException) await done; throw e }       // when saving fails, the calls after it only say it was cancelled, and done knows why
      await done; return r
    }
    const all = async s => (await req(s('profiles').getAll())).map(p => follow(p, ctx)).sort((a, b) => a.created < b.created ? -1 : a.created > b.created ? 1 : a.id < b.id ? -1 : 1)
    const count = async s => s('meta').put((await req(s('meta').get('changes')) || 0) + 1, 'changes')
    const show = (n, b) => { if (!urls.has(n)) urls.set(n, URL.createObjectURL(asBlob(b))) }
    // Safari's private windows can't store a photo as a file, only as plain bytes. Files are used wherever they work, because bytes are all read into memory at the start.
    const asBlob = b => b instanceof Blob ? b : new Blob([b], { type: 'image/jpeg' }), files = await new Promise(y => { const t = db.transaction('meta', 'readwrite'), s = t.objectStore('meta'); t.oncomplete = () => y(true); t.onabort = () => y(false); s.put(new Blob(['x']), 'try').onsuccess = () => s.delete('try') }), pack = async b => files ? b : b.arrayBuffer()
    const inUse = ps => new Set(ps.flatMap(p => withPhoto(p).map(r => r.photo)).filter(Boolean))
    // A photo no item uses is kept for a day before it is deleted, because another window may still offer to undo the change that let it go.
    await tx(async s => {
      if (!(await req(s('profiles').count()))) s('profiles').put(fresh({ name: 'My collection' }))
      const used = inUse(await all(s)), names = await req(s('photos').getAllKeys()), blobs = await req(s('photos').getAll()), was = await req(s('meta').get('loose')) || {}, loose = {}, now = Date.now()
      const back = Object.fromEntries(Object.entries(await req(s('meta').get('earlier')) || {}).filter(([, [, at]]) => now - at < DAY)); s('meta').put(back, 'earlier')
      names.forEach((n, i) => { if (used.has(n)) show(n, blobs[i]); else if (now - (was[n] ?? now) > DAY) s('photos').delete(n); else loose[n] = was[n] ?? now })
      s('meta').put(loose, 'loose')
    })
    // Photos added in another window have no picture here yet.
    const catchUp = async ps => { const need = [...inUse(ps)].filter(n => !urls.has(n)); if (need.length) (await tx(s => Promise.all(need.map(n => req(s('photos').get(n)))), false)).forEach((b, i) => b && show(need[i], b)) }
    const wire = typeof BroadcastChannel === 'function' ? new BroadcastChannel('collection') : null; if (wire) wire.onmessage = () => onOutside()
    // Everything after a save has gone through is a courtesy to the page. A problem there must not be shown as a change that wasn't saved.
    const after = async f => { try { return await f() } catch (e) { console.warn('That was saved. Afterwards the browser said:', e) } }
    let asked = false; const saved = async () => { wire?.postMessage('changed'); if (!asked) { asked = true; navigator.storage?.persist?.().catch(() => { }) } onChange(await status()) }
    const status = () => tx(async s => { const n = await req(s('meta').get('changes')) || 0, b = await req(s('meta').get('backup')); return { unsaved: n - (b?.changes || 0), at: b?.at || null } }, false)

    // The photo an item had before its last replacement can be put back for a day, as on a computer. Taking a photo out on purpose deletes it, and the one before it, at once.
    const slot = d => `${d.profile} ${d.item}`, before = async (s, d) => { const [n, at] = (await req(s('meta').get('earlier')) || {})[slot(d)] || []; return n && Date.now() - at < DAY ? n : null }
    async function swapPhoto(s, p, d, o, kept) {
      const old = o.photo, first = await before(s, d), back = await req(s('meta').get('earlier')) || {}, loose = await req(s('meta').get('loose')) || {}, now = Date.now(); o.photo = null; delete back[slot(d)]
      if (d.back) { if (!first || !await req(s('photos').getKey(first))) fail('The earlier photo is no longer kept.'); o.photo = first; delete loose[first] }
      else if (kept) { o.photo = hex(32) + '.jpg'; s('photos').put(kept, o.photo) }
      const others = inUse([p, ...(await all(s)).filter(x => x.id !== p.id)])
      if (o.photo && old) { back[slot(d)] = [old, now]; if (!others.has(old)) loose[old] = now }
      if (!o.photo) for (const n of [old, first]) if (n && !others.has(n)) { s('photos').delete(n); delete loose[n] }
      s('meta').put(back, 'earlier'); s('meta').put(loose, 'loose')
    }
    async function call(path, d) {
      if (path === '/api/photo/earlier') return tx(async s => { const n = await before(s, d); return { photo: n && await req(s('photos').getKey(n)) ? n : null } }, false)
      if (path === '/api/profiles') { const ps = await tx(all, false); await catchUp(ps); return ps }
      let r, img = path === '/api/photo' && d.images?.length ? await shrink(d.images[0]) : null; const kept = img && await pack(img)
      if (path === '/api/profile/remove') r = await tx(async s => { s('profiles').delete(d.id); let left = (await all(s)).filter(p => p.id !== d.id); if (!left.length) { left = [fresh({ name: 'My collection' })]; s('profiles').put(left[0]) } await count(s); return left })
      else if (path === '/api/profile' && !d.id) r = await tx(async s => { const p = fresh(d); s('profiles').put(p); await count(s); return p })
      else r = await tx(async s => {
        const had = await req(s('profiles').get(d.profile || d.id || '')); if (!had) fail('That profile no longer exists.'); const was = follow(had, ctx); let p
        if (path === '/api/photo') { p = structuredClone(was); const mine = at(p.owned, d.item), o = mine || at(p.wanted, d.item); if (!o) fail('Add the item to your collection or wishlist first.'); await swapPhoto(s, p, d, o, img && kept); if (!mine && !o.photo) delete o.photo }
        else { const have = new Set(await req(s('photos').getAllKeys())); p = change(was, path, d, { ...ctx, hasPhoto: n => have.has(n) }) }
        s('profiles').put(p); await count(s); return p
      })
      await after(async () => { if (img) show((at(r.owned, d.item) || r.wanted[d.item]).photo, img); await catchUp([].concat(r)); await saved() }); return r
    }
    async function backup() {
      const { profiles, names, blobs, changes } = await tx(async s => ({ profiles: await all(s), names: await req(s('photos').getAllKeys()), blobs: await req(s('photos').getAll()), changes: await req(s('meta').get('changes')) || 0 }), false)
      const used = inUse(profiles), have = new Set(names), lost = []
      for (const p of profiles) for (const r of withPhoto(p)) if (r.photo && !have.has(r.photo)) { lost.push({ profile: p.name, item: r.title, photo: r.photo }); r.photo = null }          // left out of the item, so the file can be read, and listed, so nobody takes it for complete
      const parts = [JSON.stringify({ format: FORMAT, version: 1, made: today(), profiles, ...(lost.length ? { lost } : {}) }).slice(0, -1), ',"photos":{']; let first = true
      for (const [i, n] of names.entries()) if (used.has(n)) { const b = new Uint8Array(await asBlob(blobs[i]).arrayBuffer()); let t = ''; for (let k = 0; k < b.length; k += 8192) t += String.fromCharCode(...b.subarray(k, k + 8192)); parts.push(new Blob([`${first ? '' : ','}"${n}":"${btoa(t)}"`])); first = false }
      parts.push('}}')
      return { lost, file: new File(parts, `collection-backup-${today()}.json`, { type: 'application/json' }), done: async () => { await tx(async s => { s('meta').put({ at: today(), changes }, 'backup') }); onChange(await status()) } }
    }
    async function restore(file, without = false) {
      if (file.size > 4e9) fail('That file is too large to open here.'); const { raw, got } = await unpack(file), read = readBackup(raw, ctx, got, without)
      for (const b of read.photos.values()) { let im; try { im = await createImageBitmap(asBlob(b)) } catch { fail(BROKEN) } im.close() }          // every one has to open before anything is saved
      const here = async n => { const b = await tx(s => req(s('photos').get(n)), false); return b && new Uint8Array(await asBlob(b).arrayBuffer()) }, { profiles, photos } = await settle(read, here), used = inUse(profiles)
      const blobs = await Promise.all([...photos].filter(([n]) => used.has(n)).map(async ([n, b]) => [n, await pack(asBlob(b))]))
      const r = await tx(async s => { const c = combine(await all(s), profiles), have = new Set(await req(s('photos').getAllKeys())), missing = blobs.filter(([n]) => !have.has(n)); if (c.add.length || missing.length) { c.add.forEach(p => s('profiles').put(p)); c.drop.forEach(i => s('profiles').delete(i)); missing.forEach(([n, b]) => s('photos').put(b, n)); await count(s) } return c })          // one transaction, so a failure or a closed tab leaves nothing behind
      await after(async () => { blobs.forEach(([n, b]) => show(n, b)); await saved() }); return read.lost ? { ...r, lost: read.lost } : r
    }
    return { call, backup, restore, status, pic: n => urls.get(n) || '' }
  }
  return { open, change, follow, fresh, readBackup, unpack, settle, combine, whole, today }
})()
if (typeof module !== 'undefined') module.exports = Store
