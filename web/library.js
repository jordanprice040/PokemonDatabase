// The search, collection, wishlist and binder pages. index.html calls Library(...) once the catalogue has loaded.
const Library = ({ $, esc, api, live, demo, factsHtml, go, shot }) => {
  let sets = [], items = [], byId = new Map(), names = [], kinds = [], profs = [], P = null, shown = 60, open = null, page = 0, moving = null, picked = null, undo = null, C = null, several = false, chosen = new Set(), match = null, imp = null
  const slug = s => s.toLowerCase().replace(/[^a-z]+/g, '-'), n = x => x.toLocaleString('en-US'), many = (c, w, ws = w + 's') => `${n(c)} ${c === 1 ? w : ws}`
  const opt = (v, t, on) => `<option value="${esc(v)}"${on ? ' selected' : ''}>${esc(t)}</option>`, val = i => $(i).value.trim()
  const COLOURS = ['blue', 'red', 'green', 'gold', 'violet', 'slate'], CUR = ['JPY', 'USD', 'EUR', 'GBP'], money = (p, c) => new Intl.NumberFormat('en-US', { style: 'currency', currency: c, maximumFractionDigits: c === 'JPY' ? 0 : 2 }).format(p)
  const SORT = { best: 'Best match', dex: 'Pokédex number', pokemon: 'Pokémon name', name: 'Item name', number: 'Item number', year: 'Year of release', kind: 'Product type', set: 'Set', added: 'Date added', priority: 'Priority' }
  const SHAPE = {
    Cards: '<path d="M22 14h42a6 6 0 0 1 6 6v60a6 6 0 0 1-6 6H22a6 6 0 0 1-6-6V20a6 6 0 0 1 6-6zm54 12 8 3a6 6 0 0 1 4 8L74 78z"/>', Stickers: '<path d="M20 12h60a8 8 0 0 1 8 8v40L60 88H20a8 8 0 0 1-8-8V20a8 8 0 0 1 8-8zm44 76 24-24H70a6 6 0 0 0-6 6z"/>',
    'Arcade pieces': '<path fill-rule="evenodd" d="M50 8a42 42 0 1 0 0 84 42 42 0 0 0 0-84zm0 12a30 30 0 1 1 0 60 30 30 0 0 1 0-60zm0 9a21 21 0 1 0 0 42 21 21 0 0 0 0-42z"/>', 'Discs and coins': '<path fill-rule="evenodd" d="M50 8a42 42 0 1 0 0 84 42 42 0 0 0 0-84zm0 9a33 33 0 1 1 0 66 33 33 0 0 1 0-66zm-6 15v36h12V32z"/>',
    Plush: '<path d="M26 12a16 16 0 0 0-10 28 38 38 0 1 0 68 0 16 16 0 0 0-22-23 38 38 0 0 0-24 0 16 16 0 0 0-12-5z"/>', 'Figures and toys': '<path d="M50 6a17 17 0 0 1 10 31c10 4 15 14 15 26v13h9a4 4 0 0 1 4 4v12H12V80a4 4 0 0 1 4-4h9V63c0-12 5-22 15-26A17 17 0 0 1 50 6z"/>', 'Other items': '<path d="M8 28h84v14a8 8 0 0 0 0 16v14H8V58a8 8 0 0 0 0-16z"/>'
  }
  const src = i => i.photo ? (live ? '/mine/' + i.photo : i.photo) : i.ref ? '/api/reference?id=' + encodeURIComponent(i.id) : ''
  const tile = (i, o = {}) => `<span class="tile k-${slug(i.kind)}${o.mini ? ' mini' : ''}${i.ghost ? ' ghost' : ''}">${src(i) ? `<img${i.photo ? '' : ' class="ref"'} src="${esc(src(i))}" alt="" loading="lazy">` : `<svg viewBox="0 0 100 100" aria-hidden="true">${SHAPE[i.kind] || SHAPE['Other items']}</svg>${i.dex.length ? `<b>${i.dex[0]}</b>` : ''}<span>${esc(i.poke || '')}</span><small>${esc(i.title)}</small>`}${i.qty > 1 && !o.mini ? `<em>×${i.qty}</em>` : ''}</span>`
  const meta = i => [i.dex.length ? i.dex.slice(0, 3).map(d => `${names[d - 1]} #${d}`).join(', ') + (i.dex.length > 3 ? ` and ${i.dex.length - 3} more` : '') : '', i.kind, i.number ? 'No. ' + i.number : '', i.year || 'Year unknown'].filter(Boolean).map(esc).join(' · ')

  // ---- the active profile ----------------------------------------------------------------
  const PRI = { high: 0, normal: 1, low: 2 }
  const gone = (id, r) => ({ id, title: r.title, dex: [], kind: 'Other items', line: '', set: 'No longer in the catalogue', year: null, number: null, poke: null, k: Core.norm(r.title), w: [] })
  const ownItem = (id, d) => Core.make({ id, title: d.title, dex: d.dex, kind: d.kind, line: d.line, set: d.set, number: d.number, year: d.year, lang: d.lang || null, own: true }, C)
  const added = () => Object.entries(P.custom || {}).map(([id, d]) => ownItem(id, d)), every = () => [...added(), ...items], get = id => byId.get(id) || P.custom?.[id] && ownItem(id, P.custom[id])
  const list = k => Object.entries(P[k]).map(([id, r]) => ({ ...(get(id) || gone(id, r)), added: r.added, photo: r.photo, qty: r.qty, priority: PRI[r.priority] }))
  const mine = () => list('owned'), wants = () => list('wanted'), has = i => P.owned[i.id] ? 'owned' : P.wanted[i.id] ? 'wanted' : ''
  const take = p => { const at = profs.findIndex(x => x.id === p.id); at < 0 ? profs.push(p) : profs[at] = p; if (!P || P.id === p.id) P = p; return p }
  const remember = () => { try { localStorage.setItem('profile', P.id) } catch { } }
  // The web demo has no server, so the same calls change a copy in the page.
  function fake(path, b) {
    const p = structuredClone(profs.find(x => x.id === (b.profile || b.id))), id = newId
    if (path === '/api/mark') return fake('/api/marks', { profile: b.profile, marks: [b] })
    if (path === '/api/marks') {
      p.custom ||= {}; for (const [i, d] of Object.entries(b.custom || {})) if (d) p.custom[i] = { dex: [], ...d, year: +d.year || null }
      for (const m of b.marks || []) for (const k of ['owned', 'wanted']) if (m[k]) p[k][m.item] = { added: today(), qty: 1, priority: 'normal', currency: 'JPY', ...m[k], title: byId.get(m.item)?.title || p.custom[m.item]?.title || m.item, qty: +(m[k].qty || 1) }; else delete p[k][m.item]
      for (const [i, d] of Object.entries(b.custom || {})) if (!d) for (const k of ['custom', 'owned', 'wanted']) delete p[k][i]
    }
    if (path === '/api/photo') p.owned[b.item].photo = b.images[0] || null
    if (path === '/api/binder') { const x = { ...b.binder, id: b.binder.id || id() }, at = p.binders.findIndex(y => y.id === x.id); at < 0 ? p.binders.push(x) : p.binders[at] = x }
    if (path === '/api/binder/remove') p.binders = p.binders.filter(x => x.id !== b.id)
    if (path === '/api/profile') return p ? { ...p, name: b.name, colour: b.colour } : { id: id(), created: today(), name: b.name, colour: b.colour, owned: {}, wanted: {}, binders: [] }
    if (path === '/api/profile/remove') { const left = profs.filter(x => x.id !== b.id); return left.length ? left : [{ id: id(), created: today(), name: 'My collection', colour: 'blue', owned: {}, wanted: {}, binders: [] }] }
    return p
  }
  const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` }
  const call = async (path, b) => live ? api(path, b) : fake(path, b)
  const guard = async f => { try { return await f() } catch (e) { toast(e.message) } }
  // A modal dialog makes the rest of the page unclickable, so the message moves into the open one.
  const T = $('toast'), quiet = () => { up = false; if (T.matches(':popover-open')) T.hidePopover() }; let hush, up = false; function toast(text, back) { const t = T; up = true; (document.querySelector('dialog[open]') || document.body).append(t); undo = back || null; t.innerHTML = `<span>${esc(text)}</span>${back ? '<button data-a="undo">Undo</button>' : '<button data-a="hush">Close</button>'}`; if (t.matches(':popover-open')) t.hidePopover(); t.showPopover(); clearTimeout(hush); hush = setTimeout(quiet, 9000) }
  // Sets owned and wanted together, and offers the way back.
  async function mark(id, owned, wanted, say) {
    const was = { profile: P.id, item: id, owned: P.owned[id] || null, wanted: P.wanted[id] || null }
    await guard(async () => { take(await call('/api/mark', { profile: P.id, item: id, owned, wanted })); draw(); if (say) toast(say, async () => { take(await call('/api/mark', was)); draw() }) })
  }
  const plain = r => JSON.parse(JSON.stringify(r ?? null))
  // Many items, and any the owner describes, saved together with one way back.
  async function marks(list, say, custom = {}) {
    const back = { profile: P.id, marks: list.map(m => ({ item: m.item, owned: plain(P.owned[m.item]), wanted: plain(P.wanted[m.item]) })), custom: Object.fromEntries(Object.keys(custom).map(k => [k, plain(P.custom?.[k])])) }
    take(await call('/api/marks', { profile: P.id, marks: list, custom })); draw(); toast(say, async () => { take(await call('/api/marks', back)); draw() })
  }
  const title = id => get(id)?.title || P.owned[id]?.title || P.wanted[id]?.title || id
  const own = id => P.owned[id] ? mark(id, null, P.wanted[id], `Removed from your collection: ${title(id)}`) : mark(id, { note: P.wanted[id]?.note }, null, P.wanted[id] ? `Moved from your wishlist to your collection: ${title(id)}` : `Added to your collection: ${title(id)}`)
  const wish = id => P.wanted[id] ? mark(id, P.owned[id], null, `Removed from your wishlist: ${title(id)}`) : mark(id, P.owned[id], {}, `Added to your wishlist: ${title(id)}`)
  const acts = id => { if (several && view === 'search' && !$('sheet').open) return `<label class="check pickme"><input type="checkbox" data-pick="${esc(id)}"${chosen.has(id) ? ' checked' : ''}><span class="vh">Select ${esc(title(id))}</span></label>`; const o = !!P.owned[id], w = !!P.wanted[id]; return `<div class="acts"><button data-a="own" data-id="${esc(id)}" aria-pressed="${o}">${o ? '✓ In collection' : 'I have this'}</button><button data-a="wish" data-id="${esc(id)}" aria-pressed="${w}">${w ? '✓ On wishlist' : 'Want it'}</button></div>` }

  // ---- search ------------------------------------------------------------------------------
  const F = ['kind', 'line', 'set', 'number', 'dex_from', 'dex_to', 'year_from', 'year_to', 'lang', 'mine'], S = { sort: 'best', desc: false, q: '' }
  const pokemon = t => { const m = String(t).match(/^\s*#?0*(\d+)\b/); if (m) return +m[1] <= names.length ? +m[1] : null; const at = names.findIndex(x => Core.norm(x) === Core.norm(t).trim()); return at < 0 ? null : at + 1 }
  function searchPage() {
    const num = (id, ph, lab) => `<label><span class="vh">${lab}</span><input id="f-${id}" inputmode="numeric" maxlength="4" placeholder="${ph}"></label>`
    $('search').innerHTML = `<div class="bar"><label class="big">Search the catalogue<input id="f-q" type="search" autocomplete="off" placeholder="Pokémon, item, set or number"></label><label>Sort by<select id="f-sort">${['best', 'pokemon', 'dex', 'name', 'number', 'year', 'kind', 'set'].map(k => opt(k, SORT[k])).join('')}</select></label><button id="f-desc" data-a="desc" aria-label="Sort order"></button></div><div class="chips" id="hints"></div>
    <div class="find"><details id="filters"${matchMedia('(max-width:860px)').matches ? '' : ' open'}><summary>Filters</summary>
    <label>Pokémon<input id="f-poke" list="dexlist" autocomplete="off" placeholder="Name or Pokédex number"></label><fieldset><legend>Pokédex numbers</legend><div class="duo">${num('dex_from', 'From', 'Pokédex number from')}${num('dex_to', 'To', 'Pokédex number to')}</div></fieldset>
    <label>Product type<select id="f-kind"></select></label><label>Brand or line<select id="f-line"></select></label><label>Set<select id="f-set"></select></label><label>Item number<input id="f-number" autocomplete="off" placeholder="e.g. 25 or 043/PCG-P"></label>
    <fieldset><legend>Year of release</legend><div class="duo">${num('year_from', 'From', 'Year from')}${num('year_to', 'To', 'Year to')}</div></fieldset><label>Language<select id="f-lang">${opt('', 'Any')}${['Japanese', 'English'].map(x => opt(x, x)).join('')}</select></label>
    <label>In my collection<select id="f-mine">${opt('', 'Show everything')}${opt('owned', 'Items I have')}${opt('missing', 'Items I don’t have')}${opt('wanted', 'Items on my wishlist')}${opt('own', 'Items I added myself')}</select></label><button data-a="reset">Clear all</button></details><div><div class="row counted"><p id="count" aria-live="polite"></p><button data-a="several" id="severalBtn"></button></div><div id="hits"></div></div></div><div id="picks" class="stick" hidden></div><datalist id="dexlist">${names.map((x, i) => `<option value="${esc(x)}">#${i + 1}</option>`).join('')}</datalist>`
    let wait; $('search').addEventListener('input', e => { if (!e.target.id.startsWith('f-')) return; clearTimeout(wait); wait = setTimeout(() => { shown = 60; if (['f-kind', 'f-line'].includes(e.target.id)) $('f-set').value = ''; results() }, e.target.tagName === 'SELECT' ? 0 : 120) })
  }
  const tally = (its, k) => { const m = new Map; for (const i of its) if (i[k]) m.set(i[k], (m.get(i[k]) || 0) + 1); return [...m] }
  const pick = (id, any, its, k) => { const was = $(id).value, t = tally(its, k); if (was && !t.some(x => x[0] === was)) t.push([was, 0]); $(id).innerHTML = opt('', any) + t.sort((a, b) => a[0].localeCompare(b[0], 'en', { numeric: true })).map(([v, c]) => opt(v, `${v} (${n(c)})`, v === was)).join('') }
  let found = []
  function results() {
    S.q = $('f-q').value; S.sort = $('f-sort').value; for (const k of F) S[k] = val('f-' + k); const typed = val('f-poke'); S.dex = pokemon(typed)
    const down = S.desc; $('f-desc').textContent = S.sort === 'year' ? (down ? 'Newest first' : 'Oldest first') : ['dex', 'number'].includes(S.sort) ? (down ? 'High to low' : 'Low to high') : (down ? 'Z to A' : 'A to Z'); $('f-desc').hidden = S.sort === 'best'
    const all = every(); pick('f-kind', 'Any', all, 'kind'); pick('f-line', 'Any', all.filter(i => !S.kind || i.kind === S.kind), 'line'); pick('f-set', 'Any', all.filter(i => (!S.kind || i.kind === S.kind) && (!S.line || i.line === S.line)), 'set')
    const bad = typed && !S.dex, x = found = bad ? [] : Core.search(all, S, has), last = S.q.trim().split(/\s+/).pop() || '', q = Core.norm(last), sug = !S.dex && q.length > 1 && !/\d/.test(q) ? names.map((m, i) => [m, i + 1]).filter(([m]) => Core.norm(m).startsWith(q)).sort((a, b) => a[0].length - b[0].length).slice(0, 5) : []
    $('hints').innerHTML = (S.dex ? `<button data-a="unpoke" aria-pressed="true">Only ${esc(names[S.dex - 1])} #${S.dex} ✕</button>` : '') + sug.map(([m, d]) => `<button data-a="only" data-id="${d}">Only ${esc(m)} #${d}</button>`).join('')
    const unknown = S.sort === 'year' ? x.filter(i => !i.year).length : 0, st = S.set && sets.find(s => s.name === S.set)
    $('count').innerHTML = bad ? `No Pokémon called “${esc(typed)}”. Pick one from the list, or use its Pokédex number.` : x.length ? `<b>${many(x.length, 'item')}</b>${unknown ? `, ${n(unknown)} with no known year at the end` : ''}${S.year_from || S.year_to ? '. Items with no known year are left out' : ''}${st ? `. <a href="${esc(st.url)}" target="_blank" rel="noopener">Source for this set</a>${st.reported ? ' (a collector site)' : ''}` : ''}` : 'Nothing in the catalogue fits. Try fewer words, or clear a filter.'
    $('hits').innerHTML = x.slice(0, shown).map(i => `<div class="hit">${tile(i, { mini: 1 })}<div><h3><button data-a="item" data-id="${esc(i.id)}">${esc(i.title)}</button></h3><p>${meta(i)}</p></div>${acts(i.id)}</div>`).join('') + (x.length > shown ? `<p style="margin-top:16px"><button data-a="more">Show ${n(Math.min(60, x.length - shown))} more</button></p>` : '') + `<p class="dim" style="margin-top:18px">Can’t find it? <button data-a="addown">Add it yourself</button></p>`
    $('severalBtn').textContent = several ? 'Done selecting' : 'Select several'; $('severalBtn').setAttribute('aria-pressed', several); picks()
  }
  function picks() {
    const e = $('picks'); e.hidden = !several; const rest = found.filter(i => !chosen.has(i.id)).length
    e.innerHTML = `<b>${n(chosen.size)} selected</b>${rest ? `<button data-a="pickall">Select all ${n(found.length)} results</button>` : ''}${chosen.size ? '<button data-a="pickown" class="main">Add to collection</button><button data-a="pickwish">Add to wishlist</button><button data-a="picknone">Clear</button>' : ''}`
  }
  const bulk = k => guard(async () => {
    const ids = [...chosen].filter(i => k === 'owned' ? !P.owned[i] : !P.owned[i] && !P.wanted[i]), skip = chosen.size - ids.length; if (!ids.length) return toast(k === 'owned' ? 'All of those are already in your collection.' : 'You already have or want all of those.')
    chosen.clear(); await marks(ids.map(item => k === 'owned' ? { item, owned: { note: P.wanted[item]?.note }, wanted: null } : { item, owned: null, wanted: {} }), `Added ${many(ids.length, 'item')} to your ${k === 'owned' ? 'collection' : 'wishlist'}.${skip ? ` ${n(skip)} ${skip === 1 ? 'was' : 'were'} there already.` : ''}`)
  })
  function reset(f = {}) { for (const k of [...F, 'q', 'poke']) $('f-' + k).value = ''; $('f-sort').value = 'best'; S.desc = false; for (const [k, v] of Object.entries(f)) { if (['line', 'set', 'kind'].includes(k)) $('f-' + k).innerHTML += opt(v, v, true); $('f-' + k).value = v } shown = 60; results() }

  // ---- collection and wishlist -----------------------------------------------------------------
  const V = { mine: { q: '', kind: '', sort: 'added', desc: true }, wish: { q: '', kind: '', sort: 'priority', desc: false } }
  const toolbar = (v, its, sorts) => `<div class="chips"><button data-a="kind" data-v="${v}" data-id="" aria-pressed="${!V[v].kind}">All ${n(its.length)}</button>${tally(its, 'kind').sort((a, b) => b[1] - a[1]).map(([k, c]) => `<button data-a="kind" data-v="${v}" data-id="${esc(k)}" aria-pressed="${V[v].kind === k}">${esc(k)} ${n(c)}</button>`).join('')}</div>
    <div class="bar"><label class="big">Search these<input id="${v}-q" type="search" autocomplete="off" value="${esc(V[v].q)}" placeholder="Pokémon, item, set or number"></label><label>Sort by<select id="${v}-sort">${sorts.map(s => opt(s, SORT[s], V[v].sort === s)).join('')}</select></label><button data-a="flip" data-v="${v}">${V[v].desc ? 'Descending' : 'Ascending'}</button></div>`
  function collection() {
    const its = mine(), v = V.mine, copies = its.reduce((a, i) => a + i.qty, 0), dex = new Set(its.flatMap(i => i.dex)), paid = {}; for (const r of Object.values(P.owned)) if (r.paid != null) paid[r.currency] = (paid[r.currency] || 0) + r.paid
    const total = new Map(sets.map(s => [s.name, s.count])), prog = tally(its.filter(i => !i.own), 'set').filter(([s]) => total.get(s) > 1).map(([s, c]) => [s, c, total.get(s)]).sort((a, b) => b[1] / b[2] - a[1] / a[2])
    $('mine').innerHTML = !its.length ? `<div class="empty"><h2>Your collection is empty</h2><p>Find something you own and press “I have this”. It shows up here, and in any binder that fits it.</p><div class="chips"><button class="main" data-a="go" data-id="search">Search the catalogue</button><button data-a="go" data-id="import">Import a list</button><button data-a="addown">Add your own item</button></div></div>` :
      `<div class="head"><h2>${esc(P.name)}</h2><span><button data-a="go" data-id="import">Import a list</button> <button data-a="addown">Add your own item</button></span></div><div class="stats"><div><b>${n(its.length)}</b>${its.length === 1 ? 'item' : 'different items'}</div>${copies > its.length ? `<div><b>${n(copies)}</b>copies in all</div>` : ''}<div><b>${n(dex.size)}</b>of ${n(names.length)} Pokémon</div>${Object.keys(paid).length ? `<div><b>${Object.entries(paid).map(([c, a]) => money(a, c)).join(' + ')}</b>paid, where you noted it</div>` : ''}</div>
      ${toolbar('mine', its, ['added', 'dex', 'pokemon', 'name', 'number', 'year', 'kind', 'set'])}<div id="mine-out"></div>${prog.length ? `<div class="sec"><h2>Sets you’ve started</h2><p class="dim">Each version counts, so a card with a blue back and a green back is two.</p>${prog.slice(0, V.all ? 999 : 6).map(([s, c, t]) => `<div class="prog"><span>${esc(s)} <span class="dim">${n(c)} of ${n(t)}</span></span><i style="--w:${c / t * 100}%"></i>${c < t ? `<button data-a="missing" data-id="${esc(s)}">See what’s missing</button>` : '<b class="exact">Complete</b>'}</div>`).join('')}${prog.length > 6 && !V.all ? `<button data-a="allsets">Show all ${n(prog.length)} sets</button>` : ''}</div>` : ''}`
    if (its.length) mineOut()
  }
  const mineOut = () => { const x = Core.search(mine(), V.mine); $('mine-out').innerHTML = x.length ? `<div class="grid">${x.slice(0, V.show || 120).map(i => `<button class="cell" data-a="item" data-id="${esc(i.id)}">${tile(i)}${esc(i.title)}</button>`).join('')}</div>${x.length > (V.show || 120) ? `<p style="margin-top:16px"><button data-a="moremine">Show ${n(Math.min(120, x.length - (V.show || 120)))} more</button></p>` : ''}` : '<p>Nothing in your collection fits.</p>' }
  function wishlist() {
    const its = wants(); $('wish').innerHTML = !its.length ? `<div class="empty"><h2>Your wishlist is empty</h2><p>Press “Want it” on anything in the catalogue. When you get it, tick it here and it moves to your collection.</p><button class="main" data-a="go" data-id="search">Search the catalogue</button></div>` :
      `<h2>${many(its.length, 'item')} on your wishlist</h2><p class="dim">Tick an item when you get it, and it moves to your collection.</p>${toolbar('wish', its, ['priority', 'added', 'dex', 'pokemon', 'name', 'number', 'year', 'kind', 'set'])}<div id="wish-out"></div>`
    if (its.length) wishOut()
  }
  const wishOut = () => { const x = Core.search(wants(), V.wish); $('wish-out').innerHTML = x.map(i => { const r = P.wanted[i.id]; return `<div class="hit wish"><button class="tick" data-a="own" data-id="${esc(i.id)}" aria-label="Got it: ${esc(i.title)}" title="Got it">✓</button>${tile(i, { mini: 1 })}<div><h3><button data-a="item" data-id="${esc(i.id)}">${esc(i.title)}</button></h3><p>${r.priority === 'high' ? '<b class="probable">High priority</b> · ' : r.priority === 'low' ? 'Low priority · ' : ''}${meta(i)}${r.most != null ? ` · Up to ${money(r.most, r.currency)}` : ''}${r.note ? `<br>${esc(r.note)}` : ''}</p></div><div class="acts">${!byId.has(i.id) ? '' : `<button data-want="${esc(i.id)}">Compare listings</button>`}</div></div>` }).join('') || '<p>Nothing on your wishlist fits.</p>' }

  // ---- one item ----------------------------------------------------------------------------------
  let sheetId = null
  async function sheet(id) { sheetId = id; sheetFacts = ''; sheetDraw(); $('sheet').showModal(); const f = $('sheet-facts'); if (!byId.has(id)) return; try { const it = live ? await api('/api/item', { id }) : demo.full[id]; if (sheetId === id && $('sheet-facts')) { sheetFacts = it ? factsHtml(it) : ''; $('sheet-facts').innerHTML = sheetFacts } } catch { sheetFacts = ''; if (f) f.innerHTML = '' } }
  let sheetFacts = ''
  function sheetDraw() {
    const id = sheetId, o = P.owned[id], w = P.wanted[id], mineOnly = P.custom?.[id], i = { ...(get(id) || gone(id, o || w || { title: id })), photo: o?.photo }, s = sets[i.s], hand = P.binders.filter(b => b.fill === 'hand'), sel = (nm, all, on) => `<select data-f="${nm}">${all.map(([v, t]) => opt(v, t, v === on)).join('')}</select>`
    const price = (r, k, lab) => `<label>${lab}<input data-f="${k}" inputmode="decimal" value="${esc(r[k] ?? '')}"></label><label>Currency${sel('currency', CUR.map(c => [c, c]), r.currency || 'JPY')}</label>`
    $('sheet').innerHTML = `<div class="dlg"><div class="top"><h2>${esc(i.title)}</h2><button class="x" data-a="close" aria-label="Close">×</button></div><div class="sheet"><div>${tile(i)}</div><div><dl>${i.dex.length ? `<dt>Pokémon</dt><dd>${i.dex.map(d => `<button class="quiet" style="min-height:0;padding:0" data-a="poke" data-id="${d}">${esc(names[d - 1])} #${d}</button>`).join(', ')}</dd>` : ''}<dt>Product type</dt><dd>${esc(i.kind)}</dd><dt>Set</dt><dd>${esc(i.set || 'Not known')}</dd><dt>Item number</dt><dd>${esc(i.number || 'Not known')}</dd><dt>Released</dt><dd>${i.year || 'Not known'}</dd></dl></div></div>
    ${mineOnly ? `<p style="margin-top:14px">You added this item yourself. It isn’t in the catalogue.${mineOnly.note ? '<br>' + esc(mineOnly.note).replace(/\n/g, '<br>') : ''}</p><button data-a="editown" data-id="${esc(id)}">Edit item</button>` : ''}
    <div style="margin-top:16px">${acts(id)}</div><p class="err" id="sheet-err" role="alert"></p>
    ${o ? `<form class="form" data-k="owned"><label>Copies<input data-f="qty" inputmode="numeric" value="${o.qty}"></label><label>Condition<input data-f="condition" value="${esc(o.condition || '')}" placeholder="e.g. Near mint, PSA 8"></label>${price(o, 'paid', 'Paid in total')}<label>Date you got it<input type="date" data-f="acquired" max="${today()}" value="${esc(o.acquired || '')}"></label><label>Your photo<input type="file" id="own-photo" accept="image/*,.heic,.heif"></label><label class="wide">Notes<textarea data-f="note" rows="2">${esc(o.note || '')}</textarea></label>${o.photo ? '<button type="button" data-a="nophoto">Remove photo</button>' : ''}</form>${hand.length ? `<h3 style="margin-top:14px">Binders you fill by hand</h3>${hand.map(b => `<label class="check"><input type="checkbox" data-binder="${b.id}"${b.slots.includes(id) ? ' checked' : ''}>${esc(b.name)}</label>`).join('')}` : ''}` : w ? `<form class="form" data-k="wanted"><label>Priority${sel('priority', [['high', 'High'], ['normal', 'Normal'], ['low', 'Low']], w.priority)}</label><span></span>${price(w, 'most', 'Most you’d pay')}<label class="wide">Notes<textarea data-f="note" rows="2">${esc(w.note || '')}</textarea></label></form>` : ''}
    ${byId.has(id) ? `<p style="margin:14px 0 0"><button data-want="${esc(id)}">Compare listings for this</button></p>` : ''}<div id="sheet-facts" style="margin-top:10px">${sheetFacts || (s ? `<p class="dim">${esc(s.notes)} <a href="${esc(s.url)}" target="_blank" rel="noopener">Source</a></p>` : '')}</div></div>`
  }
  async function sheetSave(e) {
    const t = e.target, id = sheetId; $('sheet-err').textContent = ''
    try {
      if (t.id === 'own-photo') { if (!t.files[0]) return; const img = await new Promise((y, x) => { const r = new FileReader; r.onload = () => y(r.result); r.onerror = x; r.readAsDataURL(t.files[0]) }); take(await call('/api/photo', { profile: P.id, item: id, images: [img] })); sheetDraw(); return draw() }
      if (t.dataset.binder) { const b = P.binders.find(x => x.id === t.dataset.binder), slots = t.checked ? [...b.slots, id] : b.slots.map(x => x === id ? null : x); take(await call('/api/binder', { profile: P.id, binder: { ...b, slots } })); return draw() }
      const form = t.closest('form'); if (!form) return; const k = form.dataset.k, r = { ...P[k][id] }; form.querySelectorAll('[data-f]').forEach(x => r[x.dataset.f] = x.value.trim())
      take(await call('/api/mark', { profile: P.id, item: id, owned: P.owned[id] || null, wanted: P.wanted[id] || null, [k]: r })); draw()
    } catch (x) { $('sheet-err').textContent = x.message }
  }

  // ---- binders --------------------------------------------------------------------------------------
  const lay = b => Core.layout(b, mine(), wants()), ids = x => x.map(i => i ? i.id : null)
  const blank = { name: '', colour: 'blue', pockets: 9, fill: 'auto', sort: 'dex', desc: false, breaks: false, wanted: false, rule: {}, slots: [] }
  const QUICK = [{ name: 'Pokédex order', sort: 'dex' }, { name: 'By year of release', sort: 'year', breaks: true, colour: 'red' }, { name: 'By product type', sort: 'kind', breaks: true, colour: 'green' }]
  function binders() {
    if (open && P.binders.some(b => b.id === open)) return binder(); open = null
    const quick = QUICK.filter(q => !P.binders.some(b => b.name === q.name))
    $('binders').innerHTML = `<div class="top" style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center"><h2 style="margin:0">Binders</h2><button class="main" data-a="newbinder">New binder</button></div>${P.binders.length ? '' : '<p>A binder shows your items in pockets. It can fill and sort itself as your collection grows, or you can place each item yourself.</p>'}
    <div class="shelf">${P.binders.map(b => { const x = lay(b).filter(Boolean), got = x.filter(i => !i.ghost).length; return `<button class="cover c-${b.colour}" data-a="open" data-id="${b.id}"><b>${esc(b.name)}</b><span><span class="fan">${x.slice(0, 3).map(i => tile(i, { mini: 1 })).join('')}</span><p style="margin-top:12px">${many(got, 'item')}${x.length > got ? `, ${n(x.length - got)} wanted` : ''}</p></span></button>` }).join('')}</div>
    ${quick.length ? `<div class="sec"><h3>Start from a ready-made order</h3><div class="chips" style="margin-top:8px">${quick.map(q => `<button data-a="quick" data-id="${QUICK.indexOf(q)}">${q.name}</button>`).join('')}</div></div>` : ''}`
  }
  const wide = matchMedia('(min-width:960px)'), cols = b => ({ 4: 2, 9: 3, 12: 4 })[b.pockets]
  function binder() {
    const b = P.binders.find(x => x.id === open), x = lay(b), hand = b.sort === 'hand', per = b.pockets, spare = b.fill === 'hand' || hand && moving !== null, pages = Math.max(1, Math.ceil((x.length + (spare ? 1 : 0)) / per)), step = wide.matches ? 2 : 1
    page = Math.min(Math.max(0, page), pages - 1); page -= page % step; const got = x.filter(i => i && !i.ghost).length, need = x.filter(i => i?.ghost).length
    const pocket = at => { const i = x[at]; const el = hand ? 'div role="button" tabindex="0"' : 'button'; return i ? `<${el} class="pocket${picked === at ? ' sel' : ''}" data-a="pocket" data-at="${at}" data-id="${esc(i.id)}"${hand ? ' draggable="true"' : ''} aria-label="${esc(i.title)}${i.ghost ? ', on your wishlist' : ''}">${tile(i)}</${el.split(' ')[0]}>` : `<button class="pocket none" data-a="pocket" data-at="${at}" aria-label="Empty pocket"${b.fill === 'hand' && hand || moving !== null ? '' : ' disabled'}>${b.fill === 'hand' && hand && moving === null ? '+' : ''}</button>` }
    const leaf = p => p >= pages ? '<div class="leaf"></div>' : `<div class="leaf"><div class="pk" style="--cols:${cols(b)}">${Array.from({ length: per }, (_, k) => pocket(p * per + k)).join('')}</div><p><span>${esc(Core.label(b, x.slice(p * per, p * per + per)))}</span><span>Page ${p + 1}</span></p></div>`
    $('binders').innerHTML = `<button class="quiet" data-a="shelf">All binders</button><div class="tools"><div class="gap"><h2 style="margin:0">${esc(b.name)}</h2><span class="dim">${many(got, 'item')}${need ? `, ${n(need)} still wanted (dashed)` : ''}. ${b.fill === 'auto' ? 'Fills itself from your collection.' : 'You choose what goes in.'}</span></div>
    <label>Order<select id="b-sort">${['dex', 'pokemon', 'name', 'number', 'year', 'kind', 'set', 'added', 'hand'].map(s => opt(s, s === 'hand' ? 'My own order' : SORT[s], b.sort === s)).join('')}</select></label>${hand ? `<button data-a="move" aria-pressed="${moving !== null}" class="${moving !== null ? 'main' : ''}">${moving !== null ? 'Done moving' : 'Move items'}</button>` : `<button data-a="bdesc">${b.desc ? 'Descending' : 'Ascending'}</button>`}${b.fill === 'hand' ? '<button data-a="fill">Add items</button>' : ''}<button data-a="editbinder">Edit</button></div>
    ${moving !== null ? `<p role="status">${picked === null ? 'Choose the item to move.' : 'Now choose the pocket it goes in. The two swap places. You can turn the page first.'}</p>` : ''}${!x.length ? `<p>${b.fill === 'auto' ? 'Nothing in your collection fits this binder yet.' : 'This binder is empty. Add items from your collection.'}</p>` : ''}
    <div class="spread c-${b.colour}" style="--n:${step}">${Array.from({ length: step }, (_, k) => leaf(page + k)).join('')}</div><div class="turn"><button data-a="turn" data-id="-${step}"${page ? '' : ' disabled'}>Previous</button><span>${step === 2 && page + 2 <= pages ? `Pages ${page + 1} and ${page + 2}` : `Page ${page + 1}`} of ${n(pages)}</span><button data-a="turn" data-id="${step}"${page + step < pages ? '' : ' disabled'}>Next</button></div>`
  }
  const cur = () => P.binders.find(b => b.id === open)
  const put = (b, say, was) => guard(async () => { take(await call('/api/binder', { profile: P.id, binder: b })); draw(); if (say) toast(say, async () => { take(await call('/api/binder', { profile: P.id, binder: was })); draw() }) })
  const swap = (a, z) => { const b = cur(); picked = null; return a === z ? draw() : put({ ...b, slots: Core.swap(ids(lay(b)), a, z) }) }
  // Placing in an item's slot list must start from what is on screen, or a pocket that only looks empty could be overwritten.
  function choose(at) {
    const b = cur(), inb = new Set(b.slots); pickFrom(`Add to ${b.name}`, 'Search your collection', mine().filter(i => !inb.has(i.id)), '', 'dex', 'place', at, 'Everything in your collection is already in this binder.')
  }
  function pickFrom(head, label, its, q, sort, act, at, none) {
    $('dlg').innerHTML = `<div class="dlg"><div class="top"><h2>${esc(head)}</h2><button class="x" data-a="close" aria-label="Close">×</button></div><label>${label}<input id="pickq" type="search" autocomplete="off" value="${esc(q)}"></label><div id="pickout"></div></div>`
    const show = () => { const x = Core.search(its, { q: $('pickq').value, sort }); $('pickout').innerHTML = x.slice(0, 40).map(i => `<div class="hit">${tile(i, { mini: 1 })}<div><h3>${esc(i.title)}</h3><p>${meta(i)}</p></div><div class="acts"><button data-a="${act}" data-id="${esc(i.id)}" data-at="${at}">Choose</button></div></div>`).join('') + (x.length > 40 ? `<p class="dim">${n(x.length - 40)} more. Search to narrow them down.</p>` : '') || `<p>${esc($('pickq').value ? 'Nothing fits those words.' : none)}</p>` }
    $('pickq').oninput = show; show(); if (!$('dlg').open) $('dlg').showModal()
  }
  const swatches = on => `<fieldset><legend>Colour</legend><div class="sw">${COLOURS.map(c => `<label class="c-${c}"><input type="radio" name="colour" value="${c}"${c === on ? ' checked' : ''}><span></span><span class="vh">${c}</span></label>`).join('')}</div></fieldset>`
  function editBinder(b) {
    const its = mine(), r = b.rule || {}, ch = (k, all) => [...new Set([...all, r[k]].filter(Boolean))].sort((a, z) => a.localeCompare(z, 'en', { numeric: true })), pickr = (k, lab) => `<label>${lab}<select name="${k}">${opt('', 'Any')}${ch(k, its.map(i => i[k])).map(v => opt(v, v, v === r[k])).join('')}</select></label>`
    $('dlg').innerHTML = `<form class="dlg" id="bform"><div class="top"><h2>${b.id ? 'Edit binder' : 'New binder'}</h2><button type="button" class="x" data-a="close" aria-label="Close">×</button></div><label>Name<input name="name" maxlength="60" required value="${esc(b.name)}"></label>${swatches(b.colour)}
    <label>What goes in<select name="fill">${opt('auto', 'Everything in my collection that fits', b.fill === 'auto')}${opt('hand', 'Only what I place', b.fill === 'hand')}</select></label><div id="rules" class="form" style="margin:0 0 12px">${pickr('kind', 'Product type')}${pickr('line', 'Brand or line')}${pickr('set', 'Set')}<label>Pokémon<input name="poke" list="dexlist" autocomplete="off" value="${esc(r.dex ? names[r.dex - 1] : '')}" placeholder="Any"></label><label>Year from<input name="year_from" inputmode="numeric" maxlength="4" value="${r.year_from || ''}"></label><label>Year to<input name="year_to" inputmode="numeric" maxlength="4" value="${r.year_to || ''}"></label></div>
    <div class="form" style="margin:0"><label>Order<select name="sort">${['dex', 'pokemon', 'name', 'number', 'year', 'kind', 'set', 'added', 'hand'].map(s => opt(s, s === 'hand' ? 'My own order' : SORT[s], b.sort === s)).join('')}</select></label><label>Pockets on a page<select name="pockets">${[4, 9, 12].map(p => opt(p, p, p === b.pockets)).join('')}</select></label></div>
    <label class="check"><input type="checkbox" name="breaks"${b.breaks ? ' checked' : ''}>Start a new page for each region, letter, year, type or set</label><label class="check"><input type="checkbox" name="wanted"${b.wanted ? ' checked' : ''}>Show wishlist items as dashed pockets</label><p id="bcount" class="dim" aria-live="polite"></p><p class="err" id="b-err" role="alert"></p><button class="main">${b.id ? 'Save' : 'Create binder'}</button> ${b.id ? '<button type="button" data-a="delbinder">Delete binder</button>' : ''}</form>`
    const f = $('bform'), read = () => { const g = k => f.elements[k].value.trim(), dex = pokemon(g('poke')); if (g('poke') && !dex) throw Error(`No Pokémon called “${g('poke')}”.`); return { ...b, name: g('name'), colour: g('colour'), fill: g('fill'), pockets: +g('pockets'), sort: g('sort'), breaks: f.elements.breaks.checked, wanted: f.elements.wanted.checked, rule: { kind: g('kind'), line: g('line'), set: g('set'), dex, year_from: g('year_from'), year_to: g('year_to') } } }
    const peek = () => { $('rules').hidden = f.elements.fill.value === 'hand'; try { const x = read(), l = lay(x); $('b-err').textContent = ''; $('bcount').textContent = x.fill === 'hand' ? 'You add the items after you create it.' : `${many(l.filter(Boolean).length, 'item')} on ${many(Math.ceil(l.length / x.pockets), 'page')} right now. New items that fit are added by themselves.` } catch (e) { $('bcount').textContent = ''; $('b-err').textContent = e.message } }
    f.oninput = peek; peek(); f.onsubmit = async e => { e.preventDefault(); try { let x = read(); if (x.sort === 'hand' && b.sort !== 'hand' && b.id) x.slots = ids(lay({ ...x, sort: b.sort })); const old = new Set(P.binders.map(y => y.id)); take(await call('/api/binder', { profile: P.id, binder: x })); open = x.id || P.binders.find(y => !old.has(y.id)).id; if (!x.id) page = 0; $('dlg').close(); draw() } catch (y) { $('b-err').textContent = y.message } }
    $('dlg').showModal()
  }

  // ---- items the catalogue doesn't have -------------------------------------------------------------------
  const newId = () => Array.from({ length: 10 }, () => Math.floor(Math.random() * 16).toString(16)).join('')
  // d: what is known so far. id: an item to edit. photo: a picture to add with it.
  function editOwn(d = {}, id = '', photo = null) {
    const t = (k, lab, x = '') => `<label>${lab}<input name="${k}" autocomplete="off" value="${esc(d[k] ?? '')}" ${x}></label>`, dl = (i, l) => `<datalist id="${i}">${l.map(x => `<option value="${esc(x)}">`).join('')}</datalist>`
    $('dlg').innerHTML = `<form class="dlg" id="oform"><div class="top"><h2>${id ? 'Edit your item' : 'Add your own item'}</h2><button type="button" class="x" data-a="close" aria-label="Close">×</button></div>${id ? '' : '<p>For something the catalogue doesn’t have. Fill in what you know and leave the rest blank.</p>'}
    ${t('title', 'Name', 'required maxlength="300" placeholder="e.g. Shop display Pikachu"')}<div id="like" aria-live="polite"></div><div class="form" style="margin:0 0 12px"><label class="wide">Pokémon<input name="poke" autocomplete="off" value="${esc((d.dex || []).map(x => names[x - 1]).join(', '))}" placeholder="Names, separated by commas"></label><label>Product type<select name="kind">${kinds.map(k => opt(k, k, k === (d.kind || 'Other items'))).join('')}</select></label>${t('line', 'Brand or line', 'list="linelist" maxlength="60"')}${t('set', 'Set', 'maxlength="200"')}${t('number', 'Item number', 'maxlength="60"')}${t('year', 'Year of release', 'inputmode="numeric" maxlength="4"')}${t('lang', 'Language', 'list="langlist" maxlength="40"')}<label class="wide">Description<textarea name="note" rows="2" maxlength="1000">${esc(d.note || '')}</textarea></label></div>
    ${id ? '' : `<label>Add it to<select name="to">${opt('owned', 'My collection')}${opt('wanted', 'My wishlist')}</select></label>${photo ? `<label class="check"><input type="checkbox" name="photo" checked>Use my photo as its picture</label>` : ''}`}${dl('linelist', [...new Set(items.map(i => i.line))])}${dl('langlist', ['Japanese', 'English', 'Korean', 'Chinese', 'German', 'French', 'Italian', 'Spanish', 'Portuguese', 'Dutch', 'Indonesian'])}<p class="err" id="o-err" role="alert"></p><button class="main">${id ? 'Save' : 'Add item'}</button> ${id ? `<button type="button" data-a="delown" data-id="${esc(id)}">Delete item</button>` : ''}</form>`
    const f = $('oform'), g = k => f.elements[k].value.trim(), dexes = () => g('poke').split(/[,/]/).map(x => x.trim()).filter(Boolean).map(x => { const y = pokemon(x); if (!y) throw Error(`No Pokémon called “${x}”.`); return y })
    let wait; const like = () => { if (id) return; const r = g('title') ? matching()({ name: g('title'), pokemon: '', dex: '', set: g('set'), line: '', number: g('number'), year: null, lang: '' }) : { options: [] }; $('like').innerHTML = r.options.length ? `<div class="rejbox" style="margin:0 0 12px"><b>Is it one of these?</b>${r.options.slice(0, 3).map(i => `<div class="hit">${tile(i, { mini: 1 })}<div><h3>${esc(i.title)}</h3><p>${meta(i)}</p></div><div class="acts"><button type="button" data-a="instead" data-id="${esc(i.id)}">${P.owned[i.id] ? '✓ In collection' : 'Use this'}</button></div></div>`).join('')}</div>` : '' }
    f.addEventListener('input', () => { clearTimeout(wait); wait = setTimeout(() => $('oform') === f && like(), 250) }); like()
    f.onsubmit = async e => {
      e.preventDefault(); const b = f.querySelector('.main'); b.disabled = true; try {
        const key = id || 'own-' + newId(), def = { title: g('title'), dex: dexes(), note: g('note') }; for (const k of ['kind', 'line', 'set', 'number', 'year', 'lang']) def[k] = g(k)
        if (id) { await marks([{ item: id, owned: plain(P.owned[id]), wanted: plain(P.wanted[id]) }], 'Item saved.', { [id]: def }) }
        else { const to = g('to'), pic = f.elements.photo?.checked && to === 'owned'; await marks([{ item: key, owned: to === 'owned' ? {} : null, wanted: to === 'wanted' ? {} : null }], `Added to your ${to === 'owned' ? 'collection' : 'wishlist'}: ${def.title}`, { [key]: def }); if (pic) { take(await call('/api/photo', { profile: P.id, item: key, images: [photo] })); draw() } }
        $('dlg').close(); if ($('sheet').open) sheetDraw()
      } catch (x) { if ($('o-err')) $('o-err').textContent = x.message } finally { b.disabled = false }
    }
    if (!$('dlg').open) $('dlg').showModal()
  }
  const matching = () => match ||= Core.matcher(items, names)

  // ---- photo results ------------------------------------------------------------------------------------------
  // index.html leaves a [data-acts] space under each result that could be the item.
  function photoActs() { const pic = shot(); document.querySelectorAll('#out [data-acts]').forEach(e => { const id = e.dataset.acts; e.innerHTML = acts(id) + (pic && P.owned[id] && !P.owned[id].photo ? `<button data-a="usephoto" data-id="${esc(id)}">Use my photo as its picture</button>` : '') }) }

  // ---- importing a list ------------------------------------------------------------------------------------------
  function importPage() {
    if (!imp) {
      $('import').innerHTML = `<button class="quiet" data-a="go" data-id="mine">My collection</button><h2>Import a list</h2><p style="max-width:68ch">Use a spreadsheet, or paste a list with one item on each line. You check every match before anything is added.</p>
      <div class="two" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))"><div><div class="drop"><p><b>Choose a spreadsheet</b><br><small>${live ? 'Excel (.xlsx) or CSV' : 'CSV. The app on your computer also reads Excel files.'}</small></p><input type="file" id="i-file" aria-label="Spreadsheet" accept=".csv,.tsv,.txt${live ? ',.xlsx' : ''}"></div><p class="dim">Useful columns: Name, Pokémon, Set, Number, Year, Copies, Condition, Price paid, Currency, Date and Notes. Only a name is needed. A column headed “Have or want” can hold both.</p></div>
      <div><label>Or paste a list<textarea id="i-text" rows="7" placeholder="Topsun Charizard 6, blue back&#10;Carddass Part 1 Pikachu, green version"></textarea></label><label>These are items I<select id="i-list">${opt('owned', 'have')}${opt('wanted', 'want')}</select></label><button class="main" data-a="readlist">Read the list</button></div></div><p class="err" id="i-err" role="alert"></p>`; return
    }
    const r = imp.recs, un = r.filter(x => !x.pick), none = un.filter(x => x.state === 'none').length, ready = r.length - un.length, F = { all: 'All', sure: 'Matched', choose: 'Needs your choice', none: 'Not in the catalogue', have: 'Already added' }, count = k => k === 'all' ? r.length : r.filter(x => x.state === k).length, shownRows = r.map((x, i) => [x, i]).filter(([x]) => imp.f === 'all' || x.state === imp.f)
    $('import').innerHTML = `<button class="quiet" data-a="restart">Start again</button><h2>${esc(many(r.length, 'row'))} read</h2><p class="dim">${imp.note ? esc(imp.note) + ' ' : ''}Only a match that fits every word is chosen for you. The rest are left for you to pick.</p>
    ${imp.rows[0].length > 1 ? `<details${imp.head ? '' : ' open'}><summary>What each column means</summary><div class="form" style="grid-template-columns:repeat(auto-fill,minmax(180px,1fr));margin:8px 0 16px">${imp.map.map((m, i) => `<label>${esc(imp.head ? imp.rows[0][i] || `Column ${i + 1}` : imp.rows[0][i] || `Column ${i + 1}`)}<select data-col="${i}">${opt('', 'Ignore')}${Object.entries(Core.FIELDS).map(([k, v]) => opt(k, v, k === m)).join('')}</select></label>`).join('')}</div></details>` : ''}
    <div class="chips">${Object.keys(F).filter(k => k === 'all' || count(k)).map(k => `<button data-a="ifilter" data-id="${k}" aria-pressed="${imp.f === k}">${F[k]} ${n(count(k))}</button>`).join('')}</div>${none ? `<p><button data-a="ownall">Add the ${n(none)} not in the catalogue as my own items</button></p>` : ''}
    ${shownRows.slice(0, imp.show).map(([x, i]) => { const o = [...x.options]; if (x.extra) o.unshift(x.extra); return `<div class="irow"><div><b>${esc(x.rec.text)}</b><p class="dim">${[x.rec.list === 'wanted' ? 'Want' : 'Have', x.rec.qty > 1 ? `${x.rec.qty} copies` : '', x.rec.condition, x.rec.paid != null ? money(x.rec.paid, x.rec.currency || 'JPY') + (x.rec.currency ? '' : ' (no currency given)') : '', x.rec.acquired].filter(Boolean).map(esc).join(' · ')}${x.rec.bad.length ? `<br><span class="probable">Couldn’t read ${esc(x.rec.bad.join(', '))}. Kept in the notes.</span>` : ''}</p></div>
      <div><label><span class="vh">Match for ${esc(x.rec.text)}</span><select data-row="${i}">${opt('', x.state === 'have' ? 'Skip, it’s already added' : x.state === 'none' ? 'Nothing found. Skip' : 'Choose, or skip', !x.pick)}${o.map(y => opt(y.id, y.title + (x.state === 'have' ? ' (replace its details)' : ''), y.id === x.pick)).join('')}${opt('own', 'Add as my own item', x.pick === 'own')}</select></label>${x.more ? `<small>${n(x.more)} more could fit. </small>` : ''}<button class="quiet" data-a="ifind" data-id="${i}">Search the catalogue</button></div></div>` }).join('')}
    ${shownRows.length > imp.show ? `<p><button data-a="imore">Show ${n(Math.min(100, shownRows.length - imp.show))} more</button></p>` : ''}<div class="stick"><b>${n(ready)} of ${n(r.length)} ready</b><button class="main" data-a="iadd"${ready ? '' : ' disabled'}>Add ${many(ready, 'row')}</button></div>`
  }
  function judge() {
    const f = matching(), recs = Core.records(imp.head ? imp.rows.slice(1) : imp.rows, imp.map, { today: today(), list: imp.list })
    imp.recs = recs.map(rec => { const m = f(rec), id = m.state === 'sure' && m.options[0].id, own = Object.entries(P.custom || {}).find(([, d]) => Core.norm(d.title) === Core.norm(rec.name)), dup = id && (P.owned[id] || rec.list === 'wanted' && P.wanted[id]); return own && !id ? { rec, state: 'have', options: [ownItem(...own)], pick: '' } : { rec, ...m, state: dup ? 'have' : m.state, pick: id && !dup ? id : '' } })
  }
  async function readList(rows, note = '') {
    if (rows.length > 5000) throw Error('Import up to 5,000 rows at a time.'); if (!rows.length) throw Error('There is nothing to read in that list.')
    const wide = Math.max(...rows.map(r => r.length)); rows = rows.map(r => [...r, ...Array(wide - r.length).fill('')]); const c = Core.columns(rows); if (c.head && rows.length < 2) throw Error('That list has headings but no items.')
    imp = { rows, ...c, note, list: $('i-list').value, f: 'all', show: 100, recs: [] }; judge(); draw(); scrollTo(0, 0)
  }
  async function readFile(file) {
    if (file.size > 20e6) throw Error('That file is too large.')
    if (/\.xlsx$/i.test(file.name)) { if (!live) throw Error('This web version reads CSV only.'); const url = await new Promise((y, x) => { const r = new FileReader; r.onload = () => y(r.result); r.onerror = x; r.readAsDataURL(file) }), s = await api('/api/sheet', { file: url }); return readList(s.rows, `Read from the sheet “${s.sheet}”.`) }
    if (/\.(xls|ods|numbers)$/i.test(file.name)) throw Error('Save that file as .xlsx or CSV and try again.')
    const b = new Uint8Array(await file.arrayBuffer()); let t; if (b[0] === 255 && b[1] === 254) t = new TextDecoder('utf-16le').decode(b); else try { t = new TextDecoder('utf-8', { fatal: true }).decode(b) } catch { t = new TextDecoder(/[\x82-\x9f]/.test(String.fromCharCode(...b.slice(0, 4000))) ? 'shift_jis' : 'windows-1252').decode(b) }
    return readList(Core.parse(t))
  }
  async function addRows() {
    const by = new Map, custom = {}, own = new Map
    for (const x of imp.recs.filter(x => x.pick)) {
      const r = x.rec; let id = x.pick
      if (id === 'own') {
        const t = r.name || [r.pokemon, r.set, r.number].filter(Boolean).join(' '), key = [t, r.set, r.number, r.year].join('|').toLowerCase(); if (!t) throw Error(`This row has no name: ${r.text}`); id = own.get(key)
        if (!id) { own.set(key, id = 'own-' + newId()); const p = pokemon(r.pokemon || r.dex); custom[id] = { title: t, dex: p ? [p] : Core.dexIn(t, names).slice(0, 20), kind: kinds.find(k => r.kind && Core.norm(k).startsWith(Core.norm(r.kind).replace(/s$/, ''))) || 'Other items', line: r.line.slice(0, 60), set: r.set.slice(0, 200), number: r.number.slice(0, 60), year: r.year >= 1990 && r.year <= new Date().getFullYear() + 1 ? r.year : null, lang: r.lang.slice(0, 40) } }
      }
      const was = by.get(id); if (!was) { by.set(id, { ...r }); continue }
      was.qty = (was.qty || 1) + (r.qty || 1); was.paid = was.paid == null && r.paid == null ? null : (was.paid || 0) + (r.paid || 0); if (was.currency && r.currency && was.currency !== r.currency) throw Error(`Two rows for the same item use different currencies: ${r.text}`); was.currency ||= r.currency; was.note = [was.note, r.note].filter(Boolean).join('\n'); if (r.condition && r.condition !== was.condition) was.condition = [was.condition, r.condition].filter(Boolean).join(', '); if (r.list === 'owned') was.list = 'owned'
    }
    const only = o => Object.fromEntries(Object.entries(o).filter(([, v]) => v != null && v !== '')), list = [...by].map(([item, r]) => { const c = P.owned[item], w = P.wanted[item]; return r.list === 'wanted' ? { item, owned: plain(c), wanted: { ...w, ...only({ most: r.most, currency: r.currency, note: r.note }) } } : { item, wanted: null, owned: { ...c, ...only({ note: r.note || w?.note, qty: r.qty, condition: r.condition.slice(0, 60), paid: r.paid, currency: r.currency, acquired: r.acquired }) } } })
    const left = imp.recs.filter(x => !x.pick && x.state !== 'have'), before = imp; imp = left.length ? { ...imp, recs: left, f: 'all', show: 100, note: `${many(list.length, 'item')} added. These rows still need a match.` } : null
    try { await marks(list, `Added ${many(list.length, 'item')} from your list.`, custom) } catch (e) { imp = before; throw e }
    if (!left.length) go('mine'); else scrollTo(0, 0)
  }

  // ---- profiles -----------------------------------------------------------------------------------------
  function who(edit) {
    const p = edit === 'new' ? { name: '', colour: COLOURS[profs.length % 6] } : profs.find(x => x.id === edit)
    $('dlg').innerHTML = `<div class="dlg whos"><div class="top"><h2>${p ? edit === 'new' ? 'New profile' : 'Edit profile' : 'Who’s collecting?'}</h2><button class="x" data-a="close" aria-label="Close">×</button></div>${p ? `<form id="pform"><label>Name<input name="name" maxlength="60" required value="${esc(p.name)}"></label>${swatches(p.colour)}<p class="err" id="p-err" role="alert"></p><button class="main">Save</button> ${p.id ? '<button type="button" data-a="askremove">Remove profile</button>' : ''}<div id="sure"></div></form>` :
      profs.map(x => `<button class="p" data-a="be" data-id="${x.id}" aria-pressed="${x.id === P.id}"><span class="av c-${x.colour}">${esc([...x.name][0].toUpperCase())}</span><span><b>${esc(x.name)}</b><br><small>${many(Object.keys(x.owned).length, 'item')}, ${n(Object.keys(x.wanted).length)} wanted</small></span></button>`).join('') + `<p style="margin-top:12px"><button data-a="who" data-id="new">Add a profile</button> <button data-a="who" data-id="${P.id}">Edit ${esc(P.name)}</button></p><p class="dim">${live ? 'Profiles are saved on this computer only. They have no password, so anyone using this computer can open them.' : 'This web version is a sample. Changes last until you reload the page.'}</p>`}</div>`
    if (p) $('pform').onsubmit = async e => { e.preventDefault(); const f = e.target.elements; try { const s = take(await call('/api/profile', { id: p.id, name: f.name.value.trim(), colour: f.colour.value })); be(s.id); $('dlg').close() } catch (x) { $('p-err').textContent = x.message } }
    if (!$('dlg').open) $('dlg').showModal()
  }
  function be(id) { imp = null; chosen.clear(); P = profs.find(x => x.id === id) || profs[0]; remember(); open = null; page = 0; moving = picked = null; draw() }

  // ---- drawing and events ----------------------------------------------------------------------------------
  let view = 'search'
  function draw() {
    const a = document.activeElement, key = a?.dataset?.a && [a.dataset.a, a.dataset.id, a.dataset.at], inSheet = $('sheet').open
    $('whoBtn').innerHTML = `<span class="av c-${P.colour}">${esc([...P.name][0].toUpperCase())}</span><span>${esc(P.name)}</span>`
    ; ({ search: results, mine: collection, wish: wishlist, binders, import: importPage, find: photoActs })[view]?.(); if (inSheet && !$('sheet').contains(document.activeElement?.closest('form'))) sheetDraw()
    if (key && !document.contains(a)) [...(inSheet ? $('sheet') : document).querySelectorAll(`[data-a="${key[0]}"]`)].find(x => x.dataset.id === key[1] && x.dataset.at === key[2])?.focus({ preventScroll: true })
  }
  const A = {
    several: () => { several = !several; chosen.clear(); results() }, pickall: () => { found.forEach(i => chosen.add(i.id)); results() }, picknone: () => { chosen.clear(); results() }, pickown: () => bulk('owned'), pickwish: () => bulk('wanted'),
    addown: () => editOwn(view === 'search' ? { title: S.q.trim(), dex: S.dex ? [S.dex] : [], kind: S.kind || undefined } : {}), photoown: () => editOwn({ title: $('text').value.trim() }, '', shot()), editown: d => editOwn(P.custom[d.id], d.id), instead: d => { $('dlg').close(); if (!P.owned[d.id]) own(d.id) },
    delown: d => guard(async () => { const t = title(d.id); $('dlg').close(); $('sheet').close(); await marks([{ item: d.id, owned: null, wanted: null }], `Deleted ${t}`, { [d.id]: null }) }), usephoto: d => guard(async () => { take(await call('/api/photo', { profile: P.id, item: d.id, images: [shot()] })); draw() }),
    readlist: () => tell(() => readList(Core.parse($('i-text').value))), restart: () => { imp = null; draw() }, ifilter: d => { imp.f = d.id; imp.show = 100; draw() }, imore: () => { imp.show += 100; draw() }, ownall: () => { imp.recs.forEach(x => { if (x.state === 'none' && !x.pick) x.pick = 'own' }); draw() }, iadd: (d, b) => { b.disabled = true; guard(addRows).finally(() => { b.disabled = false }) },
    ifind: d => pickFrom('Find the match', 'Search the catalogue', every(), imp.recs[d.id].rec.name || imp.recs[d.id].rec.pokemon, 'best', 'ipick', d.id, ''), ipick: d => { const x = imp.recs[d.at]; x.pick = d.id; if (!x.options.some(o => o.id === d.id)) x.extra = get(d.id); $('dlg').close(); draw() },
    own: d => own(d.id), wish: d => wish(d.id), item: d => sheet(d.id), more: () => { shown += 60; results() }, moremine: () => { V.show = (V.show || 120) + 120; mineOut() }, desc: () => { S.desc = !S.desc; results() }, reset: () => reset(), go: d => go(d.id),
    only: d => { const q = $('f-q'); q.value = q.value.trim().split(/\s+/).slice(0, -1).join(' '); $('f-poke').value = names[d.id - 1]; shown = 60; results(); q.focus() }, unpoke: () => { $('f-poke').value = ''; results() }, poke: d => { $('sheet').close(); go('search'); reset({ poke: names[d.id - 1] }) },
    kind: d => { V[d.v].kind = d.id; draw() }, flip: d => { V[d.v].desc = !V[d.v].desc; draw() }, allsets: () => { V.all = true; draw() }, missing: d => { go('search'); reset({ set: d.id, mine: 'missing', sort: 'number' }) },
    close: (d, b) => b.closest('dialog').close(), hush: quiet, undo: () => { quiet(); const f = undo; undo = null; if (f) guard(f) }, nophoto: () => guard(async () => { take(await call('/api/photo', { profile: P.id, item: sheetId, images: [] })); sheetDraw(); draw() }),
    who: d => who(d.id), be: d => { be(d.id); $('dlg').close() }, askremove: () => { const x = profs.find(p => p.id === P.id); $('sure').innerHTML = `<p style="margin-top:14px">Remove ${esc(x.name)}, with ${many(Object.keys(x.owned).length, 'item')}, ${n(Object.keys(x.wanted).length)} wanted and ${many(x.binders.length, 'binder')}?${live ? ' The file is kept in private/profiles/removed.' : ''}</p><button type="button" data-a="remove">Yes, remove it</button>` },
    remove: () => guard(async () => { profs = await call('/api/profile/remove', { id: P.id }); be(profs[0].id); $('dlg').close() }),
    newbinder: () => editBinder({ ...blank }), editbinder: () => editBinder(cur()), quick: d => guard(async () => { take(await call('/api/binder', { profile: P.id, binder: { ...blank, ...QUICK[d.id] } })); draw() }), open: d => { open = d.id; page = 0; draw() }, shelf: () => { open = null; moving = picked = null; draw() },
    turn: d => { page += +d.id; draw() }, bdesc: () => put({ ...cur(), desc: !cur().desc }), move: () => { moving = moving === null ? 1 : null; picked = null; draw() }, fill: () => choose(-1),
    delbinder: () => { const b = cur(), pid = P.id; $('dlg').close(); open = null; guard(async () => { take(await call('/api/binder/remove', { profile: pid, id: b.id })); draw(); toast(`Deleted the binder ${b.name}. Your items are still in your collection.`, async () => { take(await call('/api/binder', { profile: pid, binder: b })); draw() }) }) },
    place: async d => { const b = cur(), s = b.sort === 'hand' ? ids(lay(b)) : [...b.slots]; let at = +d.at; if (at >= 0) { while (s.length <= at) s.push(null); s[at] = d.id } else s.push(d.id); await put({ ...b, slots: s }); at >= 0 ? $('dlg').close() : choose(-1) },
    pocket: d => { const at = +d.at; if (moving !== null) { if (picked === null) { if (d.id) { picked = at; draw() } } else swap(picked, at) } else d.id ? sheet(d.id) : choose(at) }
  }
  document.addEventListener('click', e => { const b = e.target.closest('[data-a]'); if (b) A[b.dataset.a](b.dataset, b); else if (e.target.closest('[data-want]')) $('sheet').close(); else if (e.target.tagName === 'DIALOG') e.target.close() })
  for (const d of ['sheet', 'dlg']) $(d).addEventListener('close', () => { if (up && $(d).contains(T)) { (document.querySelector('dialog[open]') || document.body).append(T); T.showPopover() } })      // keep the way back after the dialog it appeared in
  const tell = async f => { $('i-err').textContent = ''; try { await f() } catch (e) { $('i-err') ? $('i-err').textContent = e.message : toast(e.message) } }
  $('search').addEventListener('change', e => { const id = e.target.dataset.pick; if (id) { e.target.checked ? chosen.add(id) : chosen.delete(id); picks() } })
  $('import').addEventListener('change', e => { const t = e.target; if (t.id === 'i-file' && t.files[0]) tell(() => readFile(t.files[0])); if (t.dataset.row) { imp.recs[t.dataset.row].pick = t.value; const y = scrollY; draw(); scrollTo(0, y); $('import').querySelector(`[data-row="${t.dataset.row}"]`)?.focus({ preventScroll: true }) } if (t.dataset.col) { imp.map = imp.map.map((m, i) => i === +t.dataset.col ? t.value : t.value && m === t.value ? '' : m); judge(); draw() } })
  $('sheet').addEventListener('change', sheetSave); $('sheet').addEventListener('submit', e => e.preventDefault())
  for (const v of ['mine', 'wish']) $(v).addEventListener('input', e => { if (e.target.id === v + '-q') { V[v].q = e.target.value; v === 'mine' ? mineOut() : wishOut() } if (e.target.id === v + '-sort') { V[v].sort = e.target.value; V[v].desc = e.target.value === 'added'; draw() } })
  $('binders').addEventListener('change', e => { if (e.target.id !== 'b-sort') return; const b = cur(), to = e.target.value; moving = picked = null; page = 0; put({ ...b, sort: to, desc: false, slots: to === 'hand' ? ids(lay(b)) : b.slots }) })
  let from = null; const bd = $('binders'), pk = e => e.target.closest?.('.pocket')
  bd.addEventListener('dragstart', e => { const p = pk(e); if (p?.draggable) { from = +p.dataset.at; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', p.dataset.id) } }); bd.addEventListener('dragend', () => { from = null })
  bd.addEventListener('dragover', e => { const p = from !== null && e.target.closest('.pocket'); bd.querySelectorAll('.over').forEach(x => x.classList.remove('over')); if (p) { e.preventDefault(); p.classList.add('over') } }); bd.addEventListener('drop', e => { const p = from !== null && pk(e); if (p) { e.preventDefault(); const a = from; from = null; swap(a, +p.dataset.at) } })
  // Firefox can't drag a button, so pockets that move are divs and need their own key handling.
  bd.addEventListener('keydown', e => { if (e.target.matches('div.pocket') && ['Enter', ' '].includes(e.key)) { e.preventDefault(); e.target.click() } })
  document.addEventListener('keydown', e => { if (view === 'binders' && open && !document.querySelector('dialog[open]') && !/INPUT|SELECT|TEXTAREA/.test(e.target.tagName) && ['ArrowLeft', 'ArrowRight'].includes(e.key)) { const b = $('binders').querySelector(`.turn button:${e.key === 'ArrowLeft' ? 'first' : 'last'}-child`); if (!b.disabled) b.click() } })
  wide.addEventListener('change', () => view === 'binders' && draw())

  return {
    async start(c) {
      sets = c.sets; C = c; names = c.names; kinds = c.kinds; items = Core.unpack(c); byId = new Map(items.map(i => [i.id, i])); for (const id of c.private) byId.get(id).ref = true; profs = live ? await api('/api/profiles') : structuredClone(demo.profiles)
      let last; try { last = localStorage.getItem('profile') } catch { } P = profs.find(p => p.id === last) || profs[0]; searchPage(); return items
    },
    show(v) { view = v; if (v !== 'binders') { open = null; moving = picked = null } draw() },
    find: q => Core.search(items, { q }), photo: photoActs
  }
}
