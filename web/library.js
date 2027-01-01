// The search, collection, wishlist and binder pages. index.html calls Library(...) once the catalogue has loaded.
const Library = ({ $, esc, api, live, demo, factsHtml, go, shot, host = {} }) => {
  // host lets another page reuse these screens: pic(name), all() (resolves once the whole catalogue is there), listings, sheet(id or null), share(id), where, removed and backup. Left out, everything works as in the app on a computer.
  let sets = [], items = [], byId = new Map(), names = [], kinds = [], profs = [], P = null, shown = 60, open = null, page = 0, moving = null, picked = null, undo = null, C = null, several = false, chosen = new Set(), match = null, imp = null
  const slug = s => s.toLowerCase().replace(/[^a-z]+/g, '-'), n = x => x.toLocaleString('en-US'), many = (c, w, ws = w + 's') => `${n(c)} ${c === 1 ? w : ws}`
  const opt = (v, t, on) => `<option value="${esc(v)}"${on ? ' selected' : ''}>${esc(t)}</option>`, val = i => $(i).value.trim()
  const COLOURS = ['blue', 'red', 'green', 'gold', 'violet', 'slate', 'teal', 'pink', 'brown', 'black'], CUR = ['JPY', 'USD', 'EUR', 'GBP'], money = (p, c) => new Intl.NumberFormat('en-US', { style: 'currency', currency: c, maximumFractionDigits: c === 'JPY' ? 0 : 2 }).format(p)
  const SORT = { best: 'Best match', dex: 'Pokédex number', pokemon: 'Pokémon name', name: 'Item name', number: 'Item number', year: 'Year of release', kind: 'Product type', set: 'Set', added: 'Date added', priority: 'Priority' }
  const way = (by, down) => ['year', 'added'].includes(by) ? (down ? 'Newest first' : 'Oldest first') : by === 'priority' ? (down ? 'Lowest first' : 'Highest first') : ['dex', 'number'].includes(by) ? (down ? 'High to low' : 'Low to high') : (down ? 'Z to A' : 'A to Z')
  const TYPED = ' autocorrect="off" autocapitalize="none" spellcheck="false"'        // a phone would otherwise correct Pokémon names into ordinary words
  const SHAPE = {
    Cards: '<path d="M22 14h42a6 6 0 0 1 6 6v60a6 6 0 0 1-6 6H22a6 6 0 0 1-6-6V20a6 6 0 0 1 6-6zm54 12 8 3a6 6 0 0 1 4 8L74 78z"/>', Stickers: '<path d="M20 12h60a8 8 0 0 1 8 8v40L60 88H20a8 8 0 0 1-8-8V20a8 8 0 0 1 8-8zm44 76 24-24H70a6 6 0 0 0-6 6z"/>',
    'Arcade pieces': '<path fill-rule="evenodd" d="M50 8a42 42 0 1 0 0 84 42 42 0 0 0 0-84zm0 12a30 30 0 1 1 0 60 30 30 0 0 1 0-60zm0 9a21 21 0 1 0 0 42 21 21 0 0 0 0-42z"/>', 'Discs and coins': '<path fill-rule="evenodd" d="M50 8a42 42 0 1 0 0 84 42 42 0 0 0 0-84zm0 9a33 33 0 1 1 0 66 33 33 0 0 1 0-66zm-6 15v36h12V32z"/>',
    Plush: '<path d="M26 12a16 16 0 0 0-10 28 38 38 0 1 0 68 0 16 16 0 0 0-22-23 38 38 0 0 0-24 0 16 16 0 0 0-12-5z"/>', 'Figures and toys': '<path d="M50 6a17 17 0 0 1 10 31c10 4 15 14 15 26v13h9a4 4 0 0 1 4 4v12H12V80a4 4 0 0 1 4-4h9V63c0-12 5-22 15-26A17 17 0 0 1 50 6z"/>', 'Other items': '<path d="M8 28h84v14a8 8 0 0 0 0 16v14H8V58a8 8 0 0 0 0-16z"/>'
  }
  const rec = id => P?.owned?.[id] || P?.wanted?.[id]       // where an item's own photo is kept
  const photoOf = i => i.photo || rec(i.id)?.photo
  const src = i => {
    const photo = photoOf(i)
    if (photo) return live ? (host.pic ? host.pic(photo) : '/mine/' + photo) : photo
    if (i.ref || i.display) return !i.ref && i.display[3] || '/api/' + (i.ref ? 'reference' : 'display') + '?id=' + encodeURIComponent(i.id)
    return ''
  }
  const credit = i => {
    if (photoOf(i) || i.ref || !i.display) return ''
    const [name, url, note, , licence, terms] = i.display      // the website's approved pictures also have an address and, if they need one, a licence
    const hint = /^topsun(?:97)?-/.test(i.id) ? 'Shared front. Check the back colour separately.'
      : i.kind === 'Plush' ? 'Example plush. Tags and release may differ.'
      : i.kind === 'Arcade pieces' ? 'Design example. Check the number and grade on your piece.'
      : i.kind === 'Figures and toys' ? 'Example figure. Check the pose and markings.'
      : i.id.startsWith('scratch97-') ? 'Example card. The scratch panel may differ.'
      : 'Design example. Printing and finish may differ.'
    return `<p class="dim"><a href="${esc(src(i))}" target="_blank" rel="noopener">View image</a><br>${esc(note || hint)} <a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(name)}</a>${licence ? ` (<a href="${esc(licence)}" target="_blank" rel="noopener noreferrer license">${esc(terms)}</a>)` : ''}</p>`
  }
  SHAPE['TCG cards'] = SHAPE.Cards
  const tile = (i, o = {}) => `<span class="tile k-${slug(i.kind)}${o.mini ? ' mini' : ''}${i.ghost ? ' ghost' : ''}${i.gap ? ' gap' : ''}">${src(i) ? `<img${photoOf(i) ? '' : ' class="ref"'} src="${esc(src(i))}" alt="" loading="lazy">` : `<svg viewBox="0 0 100 100" aria-hidden="true">${SHAPE[i.kind] || SHAPE['Other items']}</svg>${i.dex.length ? `<b>${i.dex[0]}</b>` : ''}<span>${esc(i.poke || '')}</span><small>${esc(i.title)}</small>`}${i.qty > 1 && !o.mini ? `<em>×${esc(i.qty)}</em>` : ''}</span>`
  const meta = i => [i.dex.length ? i.dex.slice(0, 3).map(d => `${names[d - 1]} #${d}`).join(', ') + (i.dex.length > 3 ? ` and ${i.dex.length - 3} more` : '') : '', i.kind, i.number ? 'No. ' + i.number : '', i.year || 'Year unknown'].filter(Boolean).map(esc).join(' · ')

  // ---- the active profile ----------------------------------------------------------------
  const PRI = { high: 0, normal: 1, low: 2 }
  let whole = {}        // the catalogue with the owner's own items in front, kept until either changes
  const gone = (id, r) => ({ id, title: r.title, dex: [], kind: 'Other items', line: '', set: C.merged?.[id] ? 'Merged with another entry' : 'No longer in the catalogue', year: null, number: null, poke: null, k: Core.norm(r.title), w: [] })
  const ownItem = (id, d) => Core.make({ id, title: d.title, dex: d.dex, kind: d.kind, line: d.line, set: d.set, number: d.number, year: d.year, lang: d.lang || null, own: true }, C)
  const added = () => Object.entries(P.custom || {}).map(([id, d]) => ownItem(id, d)), every = () => { const c = P.custom, key = JSON.stringify(c || {}); if (whole.of !== items || whole.key !== key) whole = { of: items, key, all: [...added(), ...items] }; return whole.all }, get = id => byId.get(id) || P.custom?.[id] && ownItem(id, P.custom[id])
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
      for (const m of b.marks || []) for (const k of ['owned', 'wanted']) if (m[k]) p[k][m.item] = { added: today(), qty: 1, priority: 'normal', currency: 'JPY', ...m[k], title: byId.get(m.item)?.title || p.custom[m.item]?.title || m.item, qty: +(m[k].qty || 1), ...(k === 'owned' ? { keep: +(m[k].keep || 1) } : {}) }; else delete p[k][m.item]
      for (const [i, d] of Object.entries(b.custom || {})) if (!d) for (const k of ['custom', 'owned', 'wanted']) delete p[k][i]
    }
    if (path === '/api/photo') (p.owned[b.item] || p.wanted[b.item]).photo = b.images[0] || null
    if (path === '/api/binder') { const x = { ...b.binder, id: b.binder.id || id() }, at = p.binders.findIndex(y => y.id === x.id); at < 0 ? p.binders.push(x) : p.binders[at] = x }
    if (path === '/api/review') { const { [b.id]: _, ...rest } = p.reviews || {}; p.reviews = b.answer || b.note ? { ...rest, [b.id]: { name: b.name, answer: b.answer, note: b.note, on: today() } } : rest }
    if (path === '/api/binder/remove') p.binders = p.binders.filter(x => x.id !== b.id)
    if (path === '/api/profile') return p ? { ...p, name: b.name, colour: b.colour } : { id: id(), created: today(), name: b.name, colour: b.colour, owned: {}, wanted: {}, binders: [] }
    if (path === '/api/profile/remove') { const left = profs.filter(x => x.id !== b.id); return left.length ? left : [{ id: id(), created: today(), name: 'My collection', colour: 'blue', owned: {}, wanted: {}, binders: [] }] }
    return p
  }
  const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` }
  const call = async (path, b) => { if (!live) return fake(path, b); try { return await api(path, b) } catch (e) { if (/^That was changed in the meantime/.test(e.message)) setTimeout(() => sync()); throw e } }       // refused because this window was behind, so it catches up
  // Changes are made one after another, each from what the one before it left. Otherwise a note typed while a photo is still being saved would put the old photo back.
  let turn = Promise.resolve(); const inTurn = f => { const r = turn.then(f); turn = r.catch(() => { }); return r }
  const guard = async f => { try { return await f() } catch (e) { toast(e.message) } }
  // A modal dialog makes the rest of the page unclickable, so the message moves into the open one.
  const T = $('toast'), quiet = () => { up = false; if (T.matches(':popover-open')) T.hidePopover() }; let hush, up = false; function toast(text, back) { const t = T; up = true; (document.querySelector('dialog[open]') || document.body).append(t); undo = back || null; t.innerHTML = `<span>${esc(text)}</span>${back ? '<button data-a="undo">Undo</button>' : '<button data-a="hush">Close</button>'}`; if (t.matches(':popover-open')) t.hidePopover(); t.showPopover(); clearTimeout(hush); const later = () => { hush = setTimeout(() => t.matches(':hover,:focus-within') ? later() : quiet(), 9000) }; later() }
  const plain = r => JSON.parse(JSON.stringify(r ?? null)), inPlay = id => profs.find(x => x.id === id) || (() => { throw Error('That profile no longer exists.') })()
  // Records kept under a retired id belong with the entry that took its place: taking one of them out can move the other, so they are remembered and put back together.
  const kinOf = (p, ids) => { const m = C.merged || {}, to = i => m[i] || i, main = new Set(ids.map(to)), had = new Set(ids); return Object.keys({ ...p.owned, ...p.wanted }).filter(i => !had.has(i) && main.has(to(i))) }
  // Saves a list of items and returns the way back. Each goes with how it stood in this window, so what another window saved since is kept, or nothing is saved and the person is told.
  async function change(profile, list, custom = {}, then = null) {
    const p = inPlay(profile), ids = list.map(m => m.item), kin = kinOf(p, ids), m = C.merged || {}, twins = new Set(kin.map(i => m[i] || i)), had = [...ids, ...kin].map(item => ({ item, owned: plain(p.owned[item]), wanted: plain(p.wanted[item]) })), old = Object.fromEntries(Object.keys(custom).map(k => [k, plain(p.custom?.[k])])), shelves = new Map(p.binders.map(b => [b.id, plain(b)]))
    const halves = ({ owned = null, wanted = null }) => ({ owned, wanted }); let q = take(await call('/api/marks', { profile, marks: list.map((x, i) => ({ ...x, was: halves(had[i]) })), custom })); if (then) q = await then(q)
    const marks = had.map(x => ({ ...x, was: { owned: plain(q.owned[x.item]), wanted: plain(q.wanted[x.item]) }, exact: twins.has(m[x.item] || x.item) })), binders = q.binders.filter(b => shelves.has(b.id) && JSON.stringify(b) !== JSON.stringify(shelves.get(b.id))).map(b => ({ binder: shelves.get(b.id), was: plain(b) }))
    return () => inTurn(async () => { take(await call('/api/marks', { profile, marks, binders, custom: old })); draw() })
  }
  // Sets owned and wanted together, and offers the way back. Either can be a function of the record as it is when its turn comes: a note or photo may still be on its way to being saved.
  const asIs = x => x
  const mark = (id, owned, wanted, say) => { const profile = P.id; return guard(() => inTurn(async () => {
    const p = inPlay(profile), now = (v, x) => typeof v === 'function' ? v(plain(x)) : v, back = await change(profile, [{ item: id, owned: now(owned, p.owned[id]), wanted: now(wanted, p.wanted[id]) }]); draw(); if (say) toast(say, back)
  })) }
  const breath = () => new Promise(y => setTimeout(y))
  // Makes items of the catalogue's rows a few thousand at a time, so taps and typing still get through.
  const steps = async (c, from) => { const out = []; for (let at = from; at < c.items.length; at += 2000) { out.push(...Core.unpack({ ...c, items: c.items.slice(at, at + 2000) })); await breath() } return out }
  // Many items, and any the owner describes, saved together with one way back. make gets the profile as it is when its turn comes, and lists the items.
  // photo: a picture for the first of them.
  async function marks(make, say, custom = {}, photo = null) {
    const profile = P.id; await inTurn(async () => {
      const list = make(inPlay(profile)), back = await change(profile, list, custom, photo && (async q => { try { return take(await call('/api/photo', { profile, item: list[0].item, images: [photo] })) } catch (e) { say += `. Its photo was not saved: ${e.message}`; return q } })); draw(); toast(say, back)
    })
  }
  const addPhoto = (id, img) => { const profile = P.id; return inTurn(async () => { take(await call('/api/photo', { profile, item: id, images: [img] })); draw() }) }
  const title = id => get(id)?.title || P.owned[id]?.title || P.wanted[id]?.title || id
  // Taking an item out also drops what was written about it, so one stray tap is not enough when there is something to lose.
  const noted = r => !!r && (r.photo || r.note || r.condition || r.paid != null || r.value != null || r.acquired || r.qty > 1 || r.keep > 1)
  const drop = id => mark(id, null, asIs, `Removed from your collection: ${title(id)}`)
  function askDrop(id) {
    const r = P.owned[id], has = [r.photo && 'your photo', r.note && 'your notes', (r.condition || r.acquired || r.paid != null || r.value != null) && 'the details you typed', r.qty > 1 && `the count of ${n(r.qty)} copies`].filter(Boolean)
    $('dlg').innerHTML = `<div class="dlg"><div class="top"><h2>Take this out of your collection?</h2><button class="x" data-a="close" aria-label="Close">×</button></div><p><b>${esc(title(id))}</b></p><p>${has.length ? `This also removes ${has.length > 1 ? has.slice(0, -1).join(', ') + ' and ' + has[has.length - 1] : has[0]}.` : 'This also removes what you noted about it.'}</p><button class="main" data-a="close" autofocus>Keep it</button> <button data-a="drop" data-id="${esc(id)}">Take it out</button></div>`; if (!$('dlg').open) $('dlg').showModal()
  }
  // Ticked on the wishlist. Someone who already has one now has one more; it must never take the item out of the collection.
  const got = id => { const q = Math.min((P.owned[id]?.qty || 1) + 1, 9999); const seen = P.wanted[id]?.photo; return P.owned[id] ? mark(id, x => ({ ...x, qty: q, photo: x.photo || seen }), null, `You now have ${n(q)} copies: ${title(id)}`) : own(id) }
  let pic = () => null        // the Scan page's photo, which goes with an item added from there
  const fromWish = w => ({ note: w?.note, photo: w?.photo })
  const own = id => P.owned[id] ? turn.then(() => P.owned[id] && (noted(P.owned[id]) ? askDrop(id) : drop(id))) : view === 'scan' && pic() ? guard(() => marks(p => [{ item: id, owned: p.owned[id] || fromWish(p.wanted[id]), wanted: null }], `${P.wanted[id] ? 'Moved from your wishlist' : 'Added'} to your collection: ${title(id)}`, {}, pic())) : mark(id, x => x || fromWish(P.wanted[id]), null, P.wanted[id] ? `Moved from your wishlist to your collection: ${title(id)}` : `Added to your collection: ${title(id)}`)
  // An item kept under the id of a merged entry is wished for under the entry that took its place, which is where it would be saved.
  const wishId = id => P.wanted[id] || byId.has(id) ? id : C.merged?.[id] || id
  const wish = (own, id = wishId(own)) => P.wanted[id] ? mark(id, asIs, null, `Removed from your wishlist: ${title(id)}`) : view === 'scan' && pic() && !P.owned[id] ? guard(() => marks(p => [{ item: id, owned: p.owned[id] || null, wanted: p.wanted[id] || {} }], `Added to your wishlist: ${title(id)}`, {}, pic())) : mark(id, asIs, x => x || {}, `Added to your wishlist: ${title(id)}`)
  const acts = id => { if (several && view === 'search' && !$('sheet').open) return `<label class="check pickme"><input type="checkbox" data-pick="${esc(id)}"${chosen.has(id) ? ' checked' : ''}><span class="vh">Select ${esc(title(id))}</span></label>`; const o = !!P.owned[id], w = !!P.wanted[wishId(id)]; return `<div class="acts"><button data-a="own" data-id="${esc(id)}" aria-pressed="${o}">${Shell.icon(o ? 'check' : 'plus')}<span>${o ? 'In collection' : 'I have this'}</span></button><button data-a="wish" data-id="${esc(id)}" aria-pressed="${w}">${Shell.icon('wish')}<span>${w ? 'On wishlist' : 'Want it'}</span></button></div>` }

  // ---- search ------------------------------------------------------------------------------
  const F = ['kind', 'line', 'set', 'number', 'dex_from', 'dex_to', 'year_from', 'year_to', 'lang', 'bulba', 'mine'], S = { sort: 'best', desc: false, q: '', scope: '' }
  const pokemon = t => { const m = String(t).match(/^\s*#?0*(\d+)\b/); if (m) return +m[1] <= names.length ? +m[1] : null; return Core.named(t, names, C.names_ja) }
  function searchPage() {
    const num = (id, ph, lab) => `<label><span class="vh">${lab}</span><input id="f-${id}" inputmode="numeric" maxlength="4" placeholder="${ph}"></label>`
    const scope = `<div class="seg" id="scope" role="group" aria-label="Which items to search">${[['', 'All'], ['tcg', 'TCG'], ['non', 'Non-TCG']].map(([v, t]) => `<button data-a="scope" data-id="${v}">${t}</button>`).join('')}</div>`
    $('search').innerHTML = `<div id="welcome" hidden></div><div class="bar"><label class="big"><span class="vh">Search the catalogue</span><input id="f-q" type="search"${TYPED} enterkeyhint="search" autocomplete="off" placeholder="Pokémon, item, set or number"></label>${scope}<label><span class="vh">Sort by</span><select id="f-sort">${['best', 'pokemon', 'dex', 'name', 'number', 'year', 'kind', 'set'].map(k => opt(k, SORT[k])).join('')}</select></label><button id="f-desc" data-a="desc" aria-label="Sort order"></button></div><div class="chips" id="hints"></div>
    <div class="find"><details id="filters"${matchMedia('(max-width:860px)').matches ? '' : ' open'}><summary><span id="f-on">Filters</span></summary>
    <label>Pokémon<input id="f-poke"${TYPED} list="dexlist" autocomplete="off" placeholder="Name or Pokédex number"></label><fieldset><legend>Pokédex numbers</legend><div class="duo">${num('dex_from', 'From', 'Pokédex number from')}${num('dex_to', 'To', 'Pokédex number to')}</div></fieldset>
    <label>Product type<select id="f-kind"></select></label><label>Brand or line<select id="f-line"></select></label><label>Set<select id="f-set"></select></label><label>Item number<input id="f-number" autocomplete="off" placeholder="e.g. 25 or 043/PCG-P"></label>
    <fieldset><legend>Year of release</legend><div class="duo">${num('year_from', 'From', 'Year from')}${num('year_to', 'To', 'Year to')}</div></fieldset><label>Language<select id="f-lang">${opt('', 'Any')}${['Japanese', 'English'].map(x => opt(x, x)).join('')}</select></label>
    ${F.includes('pictures') ? `<label>Catalogue pictures<select id="f-pictures">${opt('', 'Any')}${opt('yes', 'With pictures')}${opt('no', 'Without pictures')}</select></label>` : ''}<label>Source<select id="f-bulba">${opt('', 'Any')}${opt('other', 'Backed by a source besides Bulbapedia')}${opt('only', 'Only Bulbapedia')}</select></label><label>In my collection<select id="f-mine">${opt('', 'Show everything')}${opt('owned', 'Items I have')}${opt('missing', 'Items I don’t have')}${opt('wanted', 'Items on my wishlist')}${opt('own', 'Items I added myself')}</select></label><div class="row"><button data-a="reset">Clear all</button><button class="main" id="f-show" data-a="seehits"></button></div></details><div><div class="row counted"><p id="count" aria-live="polite"></p><button data-a="random" id="randomBtn" aria-label="Random item">Random</button><button data-a="several" id="severalBtn"></button></div><div id="hits"></div></div></div><div id="picks" class="stick" hidden></div><datalist id="dexlist">${names.map((x, i) => `<option value="${esc(x)}">#${i + 1}</option>`).join('')}</datalist>`
    let wait; $('search').addEventListener('input', e => { if (e.target.id === 'w-poke') $('w-err').textContent = ''; if (!e.target.id.startsWith('f-')) return; clearTimeout(wait); wait = setTimeout(() => { shown = 60; if (['f-kind', 'f-line'].includes(e.target.id)) $('f-set').value = ''; results() }, e.target.tagName === 'SELECT' ? 0 : 120) })
  }
  const tally = (its, k) => { const m = new Map; for (const i of its) if (i[k]) m.set(i[k], (m.get(i[k]) || 0) + 1); return [...m] }
  const pick = (id, any, its, k) => { const was = $(id).value, t = tally(its, k); if (was && !t.some(x => x[0] === was)) t.push([was, 0]); const c = new Map(t); $(id).innerHTML = opt('', any) + Core.az([...c.keys()]).map(v => opt(v, `${v} (${n(c.get(v))})`, v === was)).join('') }
  let found = [], menus = {}, hunted = {}
  // Marking an item redraws the list. The search is only run again when something it depends on has changed.
  const hunt = all => { const key = JSON.stringify(S), who = S.mine ? P : null; if (hunted.all !== all || hunted.key !== key || hunted.who !== who) hunted = { all, key, who, hits: Core.search(S.pictures ? all.filter(i => Boolean(i.ref || i.display) === (S.pictures === 'yes')) : all, S, has) }; return hunted.hits }
  function results() {
    S.q = $('f-q').value; S.sort = $('f-sort').value; for (const k of F) S[k] = val('f-' + k); const typed = val('f-poke'); S.dex = pokemon(typed)
    const down = S.desc; $('f-desc').textContent = way(S.sort, down); $('f-desc').hidden = S.sort === 'best'
    const all = every(), menu = [S.scope, S.kind, S.line, S.set, all.length].join('|'), scoped = all.filter(i => !S.scope || (S.scope === 'tcg') === (i.kind === 'TCG cards'))
    document.querySelectorAll('#scope button').forEach(b => b.setAttribute('aria-pressed', b.dataset.id === S.scope))
    if (menus.of !== all || menus.key !== menu) { menus = { of: all, key: menu }; pick('f-kind', 'Any', scoped, 'kind'); pick('f-line', 'Any', scoped.filter(i => !S.kind || i.kind === S.kind), 'line'); pick('f-set', 'Any', scoped.filter(i => (!S.kind || i.kind === S.kind) && (!S.line || i.line === S.line)), 'set') }
    const bad = typed && !S.dex, x = found = bad ? [] : hunt(all), last = S.q.trim().split(/\s+/).pop() || '', q = Core.norm(last), sug = !S.dex && q.length > 1 && !/\d/.test(q) ? names.map((m, i) => [m, i + 1]).filter(([m]) => Core.norm(m).startsWith(q)).sort((a, b) => a[0].length - b[0].length).slice(0, 5) : []
    $('hints').innerHTML = (S.dex ? `<button data-a="unpoke" aria-pressed="true">Only ${esc(names[S.dex - 1])} #${S.dex} ✕</button>` : '') + sug.map(([m, d]) => `<button data-a="only" data-id="${d}">Only ${esc(m)} #${d}</button>`).join('')
    const unknown = S.sort === 'year' ? x.filter(i => !i.year).length : 0, st = S.set && sets.find(s => s.name === S.set)
    $('count').innerHTML = bad ? `No Pokémon called “${esc(typed)}”. Pick one from the list, or use its Pokédex number.` : x.length ? `<b>${many(x.length, 'item')}</b>${unknown ? `, ${n(unknown)} with no known year at the end` : ''}${S.year_from || S.year_to ? '. Items with no known year are left out' : ''}${st ? st.url ? `. <a href="${esc(st.url)}" target="_blank" rel="noopener">Source for this set</a>${st.reported ? ' (a collector site)' : ''}` : '. Read from real items' : ''}` : 'Nothing in the catalogue fits. Try fewer words, or clear a filter.'
    $('hits').innerHTML = (x.length ? '<h2 class="vh">Results</h2>' : '') + x.slice(0, shown).map(i => `<div class="hit">${tile(i, { mini: 1 })}<div><h3><button data-a="item" data-id="${esc(i.id)}">${esc(i.title)}</button></h3><p>${meta(i)}</p></div>${acts(i.id)}</div>`).join('') + (x.length > shown ? `<p style="margin-top:16px"><button data-a="more">Show ${n(Math.min(60, x.length - shown))} more</button></p>` : '') + `<p class="dim" style="margin-top:18px">Can’t find it? <button data-a="addown">Add it yourself</button></p>`
    $('randomBtn').hidden = !x.length
    const on = F.filter(k => S[k]).length + !!typed; $('f-on').textContent = on ? `Filters (${on} on)` : 'Filters'; $('f-show').textContent = x.length ? `Show ${many(x.length, 'item')}` : 'Nothing fits'; $('severalBtn').textContent = several ? 'Done selecting' : 'Select several'; $('severalBtn').setAttribute('aria-pressed', several); picks()
  }
  function picks() {
    const e = $('picks'); e.hidden = !several; const rest = found.filter(i => !chosen.has(i.id)).length
    e.innerHTML = `<b>${n(chosen.size)} selected</b>${rest ? `<button data-a="pickall">Select all ${n(found.length)} results</button>` : ''}${chosen.size ? '<button data-a="pickown" class="main">Add to collection</button><button data-a="pickwish">Add to wishlist</button><button data-a="picknone">Clear</button>' : ''}`
  }
  const bulk = k => guard(async () => {
    const ids = [...chosen].filter(i => k === 'owned' ? !P.owned[i] : !P.owned[i] && !P.wanted[i]), skip = chosen.size - ids.length; if (!ids.length) return toast(k === 'owned' ? 'All of those are already in your collection.' : 'You already have or want all of those.')
    chosen.clear(); await marks(p => ids.filter(i => !p.owned[i] && (k === 'owned' || !p.wanted[i])).map(item => k === 'owned' ? { item, owned: { note: p.wanted[item]?.note }, wanted: null } : { item, owned: null, wanted: {} }), `Added ${many(ids.length, 'item')} to your ${k === 'owned' ? 'collection' : 'wishlist'}.${skip ? ` ${n(skip)} ${skip === 1 ? 'was' : 'were'} there already.` : ''}`)
  })
  function reset(f = {}) { for (const k of [...F, 'q', 'poke']) $('f-' + k).value = ''; $('f-sort').value = 'best'; S.desc = false; S.scope = ''; for (const [k, v] of Object.entries(f)) { if (['line', 'set', 'kind'].includes(k)) $('f-' + k).innerHTML += opt(v, v, true); $('f-' + k).value = v } shown = 60; results(); if (Object.keys(f).length) scrollTo(0, 0) }

  // ---- collection and wishlist -----------------------------------------------------------------
  const V = { mine: { q: '', kind: '', sort: 'added', desc: true }, wish: { q: '', kind: '', sort: 'priority', desc: false } }
  const toolbar = (v, its, sorts) => `<div class="chips"><button data-a="kind" data-v="${v}" data-id="" aria-pressed="${!V[v].kind}">All ${n(its.length)}</button>${tally(its, 'kind').sort((a, b) => b[1] - a[1]).map(([k, c]) => `<button data-a="kind" data-v="${v}" data-id="${esc(k)}" aria-pressed="${V[v].kind === k}">${esc(k)} ${n(c)}</button>`).join('')}</div>
    <div class="bar"><label class="big"><span class="vh">Search these</span><input id="${v}-q" type="search"${TYPED} enterkeyhint="search" autocomplete="off" value="${esc(V[v].q)}" placeholder="Pokémon, item, set or number"></label><label><span class="vh">Sort by</span><select id="${v}-sort">${sorts.map(s => opt(s, SORT[s], V[v].sort === s)).join('')}</select></label><button data-a="flip" data-v="${v}">${way(V[v].sort, V[v].desc)}</button></div>`
  const scans = $('scan') && live ? '<button data-a="go" data-id="scan">Scan an item</button>' : ''
  function collection() {
    const its = mine(), v = V.mine, tab = `<div class="seg" role="group" aria-label="What to show"><button data-a="mtab" data-id="" aria-pressed="${!v.stats}">Items</button><button data-a="mtab" data-id="1" aria-pressed="${!!v.stats}">Stats</button></div>`, copies = its.reduce((a, i) => a + i.qty, 0), extra = its.reduce((a, i) => a + Core.spare(i), 0), dups = its.filter(Core.spare).length, dex = new Set(its.flatMap(i => i.dex)), paid = {}; for (const r of Object.values(P.owned)) if (r.paid != null) paid[r.currency] = (paid[r.currency] || 0) + r.paid
    if (v.stats && its.length) return statsPage(its, tab)
    $('mine').innerHTML = !its.length ? `<div class="empty"><h2>Your collection is empty</h2><p>Find something you own and press “I have this”. It shows up here, and in any binder that fits it.</p><div class="chips"><button class="main" data-a="go" data-id="search">Search the catalogue</button>${scans}<button data-a="go" data-id="import">Import a list</button><button data-a="addown">Add your own item</button></div></div>` :
      `<div class="head"><h2>${esc(P.name)}</h2><span class="photoacts">${scans}<button data-a="addown">Add your own item</button><button data-a="go" data-id="import">Import a list</button><button data-a="trade">Trade list</button><button data-a="export">Export or print</button></span></div>${tab}<div class="stats"><div><b>${n(its.length)}</b>${its.length === 1 ? 'item' : 'different items'}</div>${copies > its.length ? `<div><b>${n(copies)}</b>copies in all</div>` : ''}${extra ? `<div><b>${n(extra)}</b>spare</div>` : ''}<div><b>${n(dex.size)}</b>of ${n(names.length)} Pokémon</div>${Object.keys(paid).length ? `<div><b>${Object.entries(paid).map(([c, a]) => money(a, c)).join(' + ')}</b>paid, where you noted it</div>` : ''}</div>
      ${toolbar('mine', its, ['added', 'dex', 'pokemon', 'name', 'number', 'year', 'kind', 'set'])}${dups || v.spare ? `<div class="chips"><button data-a="dups" aria-pressed="${!!v.spare}">Duplicates ${n(dups)}</button> ${v.spare ? '<span class="dim">Open an item to change how many copies you keep. The rest count as spare.</span>' : ''}</div>` : ''}<div id="mine-out"></div>`
    if (its.length) mineOut()
  }
  const mineOut = () => { const x = Core.search(mine(), V.mine); $('mine-out').innerHTML = V.mine.spare && x.length ? x.map(i => `<div class="hit">${tile(i, { mini: 1 })}<div><h3><button data-a="item" data-id="${esc(i.id)}">${esc(i.title)}</button></h3><p>${meta(i)}</p></div><div class="acts"><b>${n(Core.spare(i))} spare</b><span class="dim">${n(i.qty)} copies, keeping ${n(+i.keep || 1)}</span></div></div>`).join('') : x.length ? `<div class="grid">${x.slice(0, V.show || 120).map(i => `<button class="cell" data-a="item" data-id="${esc(i.id)}">${tile(i)}${esc(i.title)}</button>`).join('')}</div>${x.length > (V.show || 120) ? `<p style="margin-top:16px"><button data-a="moremine">Show ${n(Math.min(120, x.length - (V.show || 120)))} more</button></p>` : ''}` : '<p>Nothing in your collection fits.</p>' }
  function wishlist() {
    const its = wants(); $('wish').innerHTML = !its.length ? `<div class="empty"><h2>Your wishlist is empty</h2><p>Press “Want it” on anything in the catalogue. When you get it, tick it here and it moves to your collection.</p><button class="main" data-a="go" data-id="search">Search the catalogue</button> ${scans}</div>` :
      `<h2>${many(its.length, 'item')} on your wishlist</h2><p class="dim">Tick an item when you get it, and it moves to your collection. <button class="quiet" data-a="export" data-id="wanted">Export or print this list</button> <button class="quiet" data-a="trade">Make a trade list</button></p>${toolbar('wish', its, ['priority', 'added', 'dex', 'pokemon', 'name', 'number', 'year', 'kind', 'set'])}<div id="wish-out"></div>`
    if (its.length) wishOut()
  }
  const wishOut = () => { const x = Core.search(wants(), V.wish); $('wish-out').innerHTML = x.slice(0, V.wants || 60).map(i => { const r = P.wanted[i.id]; return `<div class="hit wish"><button class="tick" data-a="got" data-id="${esc(i.id)}" aria-label="Got it: ${esc(i.title)}" title="Got it">✓</button>${tile(i, { mini: 1 })}<div><h3><button data-a="item" data-id="${esc(i.id)}">${esc(i.title)}</button></h3><p>${r.priority === 'high' ? '<b class="probable">High priority</b> · ' : r.priority === 'low' ? 'Low priority · ' : ''}${meta(i)}${r.most != null ? ` · Up to ${money(r.most, r.currency)}` : ''}${r.note ? `<br>${esc(r.note)}` : ''}</p></div><div class="acts">${!byId.has(i.id) || host.listings === false ? '' : `<button data-want="${esc(i.id)}">Compare listings</button>`}</div></div>` }).join('') + (x.length > (V.wants || 60) ? `<p style="margin-top:16px"><button data-a="morewish">Show ${n(Math.min(60, x.length - (V.wants || 60)))} more</button></p>` : '') || '<p>Nothing on your wishlist fits.</p>' }

  // ---- stats, export and the printed list -----------------------------------------------------------
  const known = r => get(r.item.id) ? r : { ...r, item: { ...r.item, set: '' } }        // for lists that leave the app: what stands in for a missing set is no set's name
  const rows = k => Object.entries(P[k]).map(([id, rec]) => ({ item: get(id) || gone(id, rec), rec, list: k })), sums = (m, by = ' + ') => Object.entries(m).map(([c, a]) => money(a, c)).join(by)
  // Bars in one colour, each with its number written beside it. of: what a full bar stands for; left out, the longest bar is full.
  const bars = (list, say = n, of) => { const top = Math.max(...list.map(r => r[1]), 1); return `<ul class="bars">${list.map(r => `<li><span>${esc(r[0])}</span><b>${say(r[1], r)}</b><i style="--w:${r[1] / (of ? of(r) : top) * 100}%"${r[1] ? '' : ' class="nil"'}></i></li>`).join('')}</ul>` }
  const started = prog => `${prog.length ? `<div class="sec"><h2>Sets you’ve started</h2><p class="dim">Each version counts, so a card with a blue back and a green back is two.</p>${prog.slice(0, V.all ? 999 : 6).map(([s, c, t]) => `<div class="prog"><span>${esc(s)} <span class="dim">${n(c)} of ${n(t)}</span></span><i style="--w:${c / t * 100}%"></i>${c < t ? `<button data-a="missing" data-id="${esc(s)}">See what’s missing</button>` : '<b class="exact">Complete</b>'}</div>`).join('')}${prog.length > 6 && !V.all ? `<button data-a="allsets">Show all ${n(prog.length)} sets</button>` : ''}</div>` : ''}`
  function statsPage(its, tab) {
    const s = Core.stats(rows('owned'), names.length), total = new Map(sets.map(x => [x.name, x.count])), prog = tally(its.filter(i => !i.own), 'set').filter(([x]) => total.get(x) > 1).map(([x, c]) => [x, c, total.get(x)]).sort((a, b) => b[1] / b[2] - a[1] / a[2]), cut = l => l.length > 9 ? [...l.slice(0, 8), [`${n(l.length - 8)} others`, l.slice(8).reduce((a, x) => a + x[1], 0)]] : l
    const box = (h, note, body) => `<section><h3>${h}</h3>${note ? `<p class="dim">${note}</p>` : ''}${body}</section>`, want = {}; for (const w of Object.values(P.wanted)) if (w.most != null) want[w.currency] = (want[w.currency] || 0) + w.most
    $('mine').innerHTML = `<div class="head"><h2>${esc(P.name)}</h2><span class="photoacts"><button data-a="export">Export or print</button></span></div>${tab}
    <div class="stats"><div><b>${n(s.items)}</b>${s.items === 1 ? 'item' : 'different items'}</div><div><b>${n(s.copies)}</b>${s.copies === 1 ? 'copy' : 'copies in all'}</div>${s.spare ? `<div><b>${n(s.spare)}</b>spare</div>` : ''}<div><b>${n(s.dex)}</b>of ${n(names.length)} Pokémon</div></div>
    <div class="charts">${box('Money', 'Only what you typed in. Nothing here is a price from a shop or a sale.', `<dl class="sums"><dt>Paid</dt><dd>${s.priced ? `<b>${sums(s.paid, '<br>')}</b><small>noted for ${n(s.priced)} of ${many(s.items, 'item')}</small>` : 'Nothing noted yet. Open an item to add what you paid.'}</dd><dt>Your estimates</dt><dd>${s.valued ? `<b>${sums(s.value, '<br>')}</b><small>noted for ${n(s.valued)} of ${many(s.items, 'item')}</small>` : 'Nothing noted yet.'}</dd>${Object.keys(want).length ? `<dt>Wishlist limits</dt><dd><b>${sums(want, '<br>')}</b><small>the most you’d pay, where you noted it</small></dd>` : ''}</dl>`)}
    ${s.spent.map(([c, y]) => box(`Paid by year, in ${esc(c)}`, 'By the date you got each item.', bars(y, v => money(v, c)))).join('')}
    ${box('Pokémon by region', '', bars(s.regions, (v, r) => `${n(v)} of ${n(r[2])}`, r => r[2]))}${box('Product types', '', bars(s.kinds))}${box('Brands and lines', '', bars(cut(s.lines)))}${box('Year of release', '', bars(s.years))}</div>${started(prog)}`
  }
  const save = async (name, data, type) => {
    const file = new File([data], name, { type }); if (host.save) return host.save(file)
    if (!live && window.claude?.use) { const d = await window.claude.use('downloads'); if (!d) throw Error('This sample page can’t save files here. The app can.'); return d.save({ filename: name, data: file }) }
    const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(file), download: name }); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 60000)
  }
  function exportBox(which = 'owned') {
    const own = Object.keys(P.owned).length, want = Object.keys(P.wanted).length, all = { owned: `My collection (${n(own)})`, wanted: `My wishlist (${n(want)})`, both: `Both (${n(own + want)})` }, types = tally([...rows('owned'), ...rows('wanted')].map(r => r.item), 'kind').sort((a, b) => b[1] - a[1])
    $('dlg').innerHTML = `<form class="dlg" id="xform"><div class="top"><h2>Export or print</h2><button type="button" class="x" data-a="close" aria-label="Close">×</button></div><div class="form" style="margin:0 0 12px"><label>What to include<select name="which">${Object.entries(all).map(([v, t]) => opt(v, t, v === which)).join('')}</select></label><label>Product type<select name="kind">${opt('', 'All types')}${types.map(([k, c]) => opt(k, `${k} (${n(c)})`)).join('')}</select></label></div>
    <fieldset><legend>As</legend>${[['xlsx', 'Excel spreadsheet'], ['csv', 'CSV file, for other programs'], ['print', 'List to print or save as PDF, such as for insurance']].map(([v, t], i) => `<label class="check"><input type="radio" name="as" value="${v}"${i ? '' : ' checked'}>${t}</label>`).join('')}</fieldset>
    <div id="xprint"><label class="check"><input type="checkbox" name="photos" checked>Include my photos</label><label class="check"><input type="checkbox" name="cash" checked>Include what I paid and my estimates</label><label>Printed at the top (optional, not saved)<input name="top" maxlength="200" autocomplete="off" placeholder="e.g. your name or policy number"></label></div><p class="dim" id="xnote"></p><p class="err" id="x-err" role="alert"></p><button class="main"></button></form>`
    const f = $('xform'), g = k => f.elements[k].value, show = () => { const p = g('as') === 'print'; $('xprint').hidden = !p; $('xnote').textContent = p ? '' : 'You can bring this file back in with “Import a list”. It doesn’t hold your photos or binders.'; f.querySelector('.main').textContent = p ? 'Show the list' : 'Save the file' }
    f.oninput = show; show(); f.onsubmit = async e => {
      e.preventDefault(); $('x-err').textContent = ''; try {
        const w = g('which'), k = g('kind'), r = [...(w === 'wanted' ? [] : rows('owned')), ...(w === 'owned' ? [] : rows('wanted'))].filter(x => !k || x.item.kind === k).map(known), place = new Map(Core.sort(r.map(x => x.item), 'set').map((i, at) => [i.id, at])); if (!r.length) throw Error('There is nothing to export with those choices.')
        r.sort((a, b) => (a.list === b.list ? 0 : a.list === 'owned' ? -1 : 1) || place.get(a.item.id) - place.get(b.item.id)); const name = `${{ owned: 'collection', wanted: 'wishlist', both: 'collection-and-wishlist' }[w]}-${today()}`
        if (g('as') === 'print') { const o = { photos: f.elements.photos.checked, cash: f.elements.cash.checked, top: g('top').trim() }; $('dlg').close(); return paper(r, o) }
        const t = Core.table(r, names); await (g('as') === 'csv' ? save(name + '.csv', Core.csv(t), 'text/csv') : save(name + '.xlsx', Core.xlsx(t), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')); $('dlg').close(); toast(`${many(r.length, 'item')} exported.`)
      } catch (x) { if ($('x-err')) $('x-err').textContent = x.message || 'That file was not saved.' }
    }
    if (!$('dlg').open) $('dlg').showModal()
  }
  // The printed list takes over the page while it is open. Only the owner's own photos are printed, never a reference picture.
  let papers = null, was = 0
  function onPaper(html) {
    if (papers) papers.remove(); else was = scrollY
    papers = document.createElement('div'); papers.id = 'paper'; papers.setAttribute('role', 'main'); papers.tabIndex = -1; papers.innerHTML = html
    document.body.append(papers); document.body.classList.add('papered'); scrollTo(0, 0); papers.focus()
  }
  function paper(r, o) {
    const own = r.filter(x => x.list === 'owned'), s = Core.stats(own, names.length), pics = o.photos && r.some(x => x.rec.photo), when = new Date().toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' })
    const part = (h, l, mineToo) => !l.length ? '' : `<h2>${h}</h2><table><thead><tr>${pics && l.some(x => x.rec.photo) ? '<th>Photo</th>' : ''}<th>Item</th><th>${mineToo ? 'Copies and condition' : 'Priority'}</th>${mineToo ? '<th>Date you got it</th>' : ''}${o.cash ? mineToo ? '<th class="num">Paid</th><th class="num">Your estimate</th>' : '<th class="num">Most you’d pay</th>' : ''}</tr></thead><tbody>${l.map(({ item: i, rec: c }) => `<tr>${pics && l.some(x => x.rec.photo) ? `<td>${c.photo ? `<img src="${esc(src({ photo: c.photo }))}" alt="">` : ''}</td>` : ''}<td><b>${esc(i.title)}</b><br>${[i.set, i.number && 'No. ' + i.number, String(i.set).includes(i.year) ? '' : i.year, i.lang].filter(Boolean).map(esc).join(', ')}${c.note ? `<br>${esc(c.note)}` : ''}</td><td>${mineToo ? `${n(+c.qty || 1)}${c.condition ? ', ' + esc(c.condition) : ''}` : esc({ high: 'High', low: 'Low' }[c.priority] || 'Normal')}</td>${mineToo ? `<td class="day">${esc(c.acquired || '')}</td>` : ''}${o.cash ? (mineToo ? ['paid', 'value'] : ['most']).map(k => `<td class="num">${c[k] == null ? '' : money(c[k], c.currency)}</td>`).join('') : ''}</tr>`).join('')}</tbody></table>`
    onPaper(`<div class="ctl"><button class="main" data-a="printnow">Print or save as PDF</button><button data-a="paperclose">Back</button></div><h1>${esc(P.name)}</h1><p>${o.top ? esc(o.top) + '<br>' : ''}Listed on ${when}</p>${own.length ? `<p><b>${many(s.items, 'item')}, ${many(s.copies, 'copy', 'copies')}</b>${o.cash ? `${s.priced ? `<br>Paid: ${sums(s.paid)}, noted for ${n(s.priced)} of ${many(s.items, 'item')}` : ''}${s.valued ? `<br>Owner’s estimates: ${sums(s.value)}, noted for ${n(s.valued)} of ${many(s.items, 'item')}` : ''}<br>Prices and estimates were entered by the owner. They are not an appraisal.` : ''}</p>` : ''}${part('Collection', own, true)}${part('Wishlist', r.filter(x => x.list !== 'owned'), false)}`)
  }
  // A list to send to other collectors: spare copies and the wishlist. The box shows the exact text that leaves the app.
  function tradeBox() {
    const all = [...rows('owned').filter(r => Core.spare(r.rec)), ...rows('wanted')].map(known), place = new Map(Core.sort(all.map(r => r.item), 'set').map((i, at) => [i.id, at])); all.sort((a, b) => place.get(a.item.id) - place.get(b.item.id))
    const of = l => all.filter(r => r.list === l), kinds = tally(all.map(r => r.item), 'kind').sort((a, b) => b[1] - a[1]), when = new Date().toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' }), off = new Set, key = r => r.list + ' ' + r.item.id, phone = !!navigator.share && matchMedia('(pointer:coarse)').matches
    const group = (l, t, none) => `<fieldset><legend>${t}</legend>${of(l).length ? `<label class="check"><input type="checkbox" name="${l}" checked>Include ${many(of(l).length, 'item')}</label><details><summary>Choose items</summary><div class="tradepick">${of(l).map(r => `<label class="check" data-kind="${esc(r.item.kind)}"><input type="checkbox" data-key="${esc(key(r))}" checked>${esc(r.item.title)}</label>`).join('')}</div></details>` : `<p class="dim">${none}</p>`}</fieldset>`
    $('dlg').innerHTML = `<form class="dlg" id="tform"><div class="top"><h2>Trade list</h2><button type="button" class="x" data-a="close" aria-label="Close">×</button></div><p>For sending to other collectors. What you paid, your estimates, price limits and notes are never included.</p>
    ${group('owned', 'For trade: your spare copies', 'You have no spare copies. Open an item and set “Copies” higher than “Copies to keep”.')}${group('wanted', 'Looking for: your wishlist', 'Your wishlist is empty.')}${all.length ? `${kinds.length > 1 ? `<label>Product type<select name="kind">${opt('', 'All types')}${kinds.map(([k, c]) => opt(k, `${k} (${n(c)})`)).join('')}</select></label>` : ''}
    <label>A line at the top (optional, not saved)<input name="note" maxlength="300" autocomplete="off" placeholder="e.g. where you post to, or how to reach you"></label><label>This is what will be sent<textarea id="t-out" rows="9" readonly></textarea></label><p class="err" id="t-err" role="alert"></p>
    <div class="photoacts">${phone ? '<button type="button" class="main" data-t="share">Share</button>' : ''}<button type="button"${phone ? '' : ' class="main"'} data-t="copy">Copy the text</button><button type="button" data-t="file">Save as a text file</button><button type="button" data-t="print">Print or save as PDF</button></div><label class="check"><input type="checkbox" name="photos">Put my photos of the spare copies in the printed list</label>` : ''}</form>`
    if (!$('dlg').open) $('dlg').showModal(); if (!all.length) return
    const f = $('tform'), out = $('t-out'), val = k => f.elements[k]?.value.trim() || '', on = l => f.elements[l]?.checked, head = `Trade list, ${when}`; let list = []
    const show = () => {
      const k = val('kind'); f.querySelectorAll('[data-key]').forEach(x => { x.checked ? off.delete(x.dataset.key) : off.add(x.dataset.key) }); f.querySelectorAll('.tradepick [data-kind]').forEach(x => { x.hidden = !!k && x.dataset.kind !== k }); for (const l of ['owned', 'wanted']) { const d = f.elements[l]?.closest('fieldset').querySelector('details'); if (d) d.hidden = !on(l) }
      list = all.filter(r => on(r.list) && !off.has(key(r)) && (!k || r.item.kind === k)); out.value = list.length ? Core.tradeText(Core.trade(list), head, val('note')) : 'Nothing is chosen.'; f.querySelectorAll('[data-t]').forEach(b => { b.disabled = !list.length }); f.elements.photos.disabled = !list.some(r => r.list === 'owned' && r.rec.photo)
    }
    const copy = async () => { try { await navigator.clipboard.writeText(out.value) } catch { out.focus(); out.select(); if (!document.execCommand('copy')) throw Error('This browser would not copy it. The text is selected, so copy it yourself.') } toast('Trade list copied.') }
    f.oninput = show; show(); f.onsubmit = e => e.preventDefault()
    f.onclick = async e => {
      const b = e.target.closest('[data-t]'); if (!b) return; $('t-err').textContent = ''; try {
        if (b.dataset.t === 'copy') await copy()
        if (b.dataset.t === 'share') await navigator.share({ title: head, text: out.value })
        if (b.dataset.t === 'file') { await save(`trade-list-${today()}.txt`, out.value, 'text/plain'); toast('Trade list saved.') }
        if (b.dataset.t === 'print') { const note = val('note'), pics = f.elements.photos.checked && !f.elements.photos.disabled; $('dlg').close(); tradePaper(list, head, note, pics) }
      } catch (x) { if (x.name !== 'AbortError' && $('t-err')) $('t-err').textContent = x.message || 'That did not work. Copy the text instead.' }
    }
  }
  function tradePaper(list, head, note, pics) {
    const t = Core.trade(list), pic = id => pics && P.owned[id]?.photo ? `<img src="${esc(src({ photo: P.owned[id].photo }))}" alt="">` : ''
    const part = (h, s, mineToo) => s.length ? `<h2>${h}</h2>${s.map(([name, l]) => `<h3>${esc(name)}</h3><ul class="tradeout">${l.map(x => `<li>${mineToo ? pic(x.id) : ''}<span>${esc(x.text)}${x.note ? ` <small>${esc(x.note)}</small>` : ''}</span></li>`).join('')}</ul>`).join('')}` : ''
    onPaper(`<div class="ctl"><button class="main" data-a="printnow">Print or save as PDF</button><button data-a="paperclose">Back</button></div><h1>${esc(head)}</h1>${note ? `<p>${esc(note)}</p>` : ''}${part('For trade', t.have, true)}${part('Looking for', t.want, false)}`)
  }
  const paperClose = () => { if (!papers) return; papers.remove(); papers = null; document.body.classList.remove('papered'); scrollTo(0, was) }

  // ---- one item ----------------------------------------------------------------------------------
  let sheetId = null, slot = 0, rolled = false        // rolled: the open item came from the Random button
  const fits = (b, s) => Core.search(mine(), { ...b.rule, dex: s, dex_from: null, dex_to: null })
  async function sheet(id, s = 0, r = false) { sheetId = id; slot = s; rolled = r; sheetFacts = ''; sheetDraw(true); if (!$('sheet').open) $('sheet').showModal(); host.sheet?.(id); const f = $('sheet-facts'); if (!byId.has(id)) return; try { const it = live ? await api('/api/item', { id }) : demo.full[id]; if (sheetId === id && $('sheet-facts')) { sheetFacts = it ? factsHtml(it) : ''; $('sheet-facts').innerHTML = sheetFacts } } catch { sheetFacts = ''; if (f) f.innerHTML = '' } }
  let sheetFacts = ''
  // What is being typed when the sheet is drawn again, such as when a photo has been saved, is put back and saved too. The message with the way back stays as well.
  function sheetDraw(fresh) {
    const f = !fresh && $('sheet').querySelector('form'), key = f && f.dataset.of, draft = f ? changed(f).map(x => [x.dataset.f, x.value]) : [], a = document.activeElement, on = f && f.contains(a) && a.dataset.f, at = on && a.selectionStart, told = up && $('sheet').contains(T), file = key && $('own-photo')
    sheetHtml(); if (file && $('own-photo') && $('sheet').querySelector('form').dataset.of === key) $('own-photo').replaceWith(file)        // a photo may be being chosen for it right now
    if (told) { $('sheet').append(T); T.showPopover() }
    const g = $('sheet').querySelector('form'), field = k => g.querySelector(`[data-f="${k}"]`)
    if (fresh && g && live) {
      const [k] = g.dataset.of.split(' '), r = P[k][sheetId], d = jotted(g.dataset.of, r); if (!d) return; for (const [f, v] of d.put) if (field(f)) field(f).value = v
      if (d.clash.length) $('sheet-err').textContent = `You typed this before, and it isn’t saved, because it was changed somewhere else since. Saved now: ${d.clash.map(f => `“${stands(r, f)}”`).join(', ')}. Change anything here to save what you typed instead.`
      else keep(g, sheetId).catch(e => { if ($('sheet-err')) $('sheet-err').textContent = e.message }); return
    }
    if (!key || g?.dataset.of !== key) return
    for (const [k, v] of draft) field(k).value = v
    if (on) { field(on).focus({ preventScroll: true }); if (at != null) try { field(on).setSelectionRange(at, at) } catch { } }
    if (draft.length) keep(g, sheetId).catch(e => { if ($('sheet-err')) $('sheet-err').textContent = e.message })
  }
  function sheetHtml() {
    const id = sheetId, o = P.owned[id], w = P.wanted[id], mineOnly = P.custom?.[id], i = { ...(get(id) || gone(id, o || w || { title: id })), photo: (o || w)?.photo }, s = sets[i.s], hand = P.binders.filter(b => b.fill === 'hand'), sel = (nm, all, on) => `<select data-f="${nm}">${all.map(([v, t]) => opt(v, t, v === on)).join('')}</select>`
    const PICK = '<label>Your photo<input type="file" id="own-photo" accept="image/*,.heic,.heif"></label>', ownPhoto = r => r.photo ? '<button type="button" data-a="nophoto">Remove photo</button> <button type="button" data-a="photoback" hidden>Put the earlier photo back</button>' : ''
    const price = (r, k, lab) => `<label>${lab}<input data-f="${k}" inputmode="decimal" value="${esc(r[k] ?? '')}"></label><label>Currency${sel('currency', CUR.map(c => [c, c]), r.currency || 'JPY')}</label>`
    $('sheet').innerHTML = `<div class="dlg"><div class="top"><h2>${esc(i.title)}</h2><button class="x" data-a="close" aria-label="Close">×</button></div><div class="sheet"><div>${tile(i)}${credit(i)}</div><div><dl>${i.dex.length ? `<dt>Pokémon</dt><dd>${i.dex.map(d => `<button class="quiet" style="min-height:0;padding:0" data-a="poke" data-id="${d}">${esc(names[d - 1])} #${d}</button>`).join(', ')}</dd>` : ''}<dt>Type</dt><dd>${esc(i.kind)}</dd>${i.line && !i.own && also.sets ? `<dt>Line</dt><dd><button class="quiet" style="min-height:0;padding:0" data-g="line" data-id="${Core.norm(i.line).replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')}">${esc(i.line)}</button></dd>` : ''}<dt>Set</dt><dd>${esc(i.set || 'Not known')}</dd><dt>Number</dt><dd>${esc(i.number || 'Not known')}</dd><dt>Released</dt><dd>${i.year || 'Not known'}</dd>${i.bulba == null ? '' : `<dt>Source</dt><dd>${['Doesn’t rely on Bulbapedia', 'Some details come only from Bulbapedia', 'Only Bulbapedia says what this item is'][i.bulba]}</dd>`}</dl></div></div>
    ${mineOnly ? `<p style="margin-top:14px">You added this item yourself. It isn’t in the catalogue.${mineOnly.note ? '<br>' + esc(mineOnly.note).replace(/\n/g, '<br>') : ''}</p><button data-a="editown" data-id="${esc(id)}">Edit item</button>` : ''}${C.merged?.[id] && !byId.has(id) ? `<p style="margin-top:14px">The catalogue now lists this as <button class="quiet" style="min-height:0;padding:0" data-a="item" data-id="${esc(C.merged[id])}">${esc(title(C.merged[id]))}</button>. You had saved both, with different details, so both were kept. To keep one, copy over what you need and take the other out.</p>` : ''}
    <div style="margin-top:16px">${acts(id)}<div class="photoacts">${rolled ? '<button data-a="random">Another random item</button>' : ''}${also.guide && kin(i) > 1 ? `<button data-g="check" data-id="${esc(id)}">Check which version I have</button>` : ''}${slot && open && fits(cur(), slot).filter(x => x.id !== id).length ? ` <button data-a="other" data-id="${slot}">Show a different ${esc(names[slot - 1])}</button>` : ''}${host.share && byId.has(id) ? ` <button data-a="share" data-id="${esc(id)}">Share this item</button>` : ''}</div></div>${byId.has(id) && host.extra?.(id) || ''}<p class="err" id="sheet-err" role="alert"></p>
    ${o ? `<form class="form" data-k="owned" data-of="${esc(`owned ${P.id} ${id}`)}"><label>Copies<input data-f="qty" inputmode="numeric" value="${esc(o.qty)}"></label><label>Copies to keep<input data-f="keep" inputmode="numeric" value="${esc(o.keep || 1)}"></label><label>Condition<input data-f="condition" maxlength="60" value="${esc(o.condition || '')}" placeholder="e.g. Near mint, PSA 8"></label>${price(o, 'paid', 'Paid in total')}<label>Your estimate of its value<input data-f="value" inputmode="decimal" value="${esc(o.value ?? '')}"></label><label>Date you got it<input type="date" data-f="acquired" max="${today()}" value="${esc(o.acquired || '')}"></label>${PICK}<label class="wide">Notes<textarea data-f="note" rows="2" maxlength="1000">${esc(o.note || '')}</textarea></label>${ownPhoto(o)}</form>${hand.length ? `<h3 style="margin-top:14px">Binders you fill by hand</h3>${hand.map(b => `<label class="check"><input type="checkbox" data-binder="${esc(b.id)}"${b.slots.includes(id) ? ' checked' : ''}>${esc(b.name)}</label>`).join('')}` : ''}` : w ? `<form class="form" data-k="wanted" data-of="${esc(`wanted ${P.id} ${id}`)}"><label>Priority${sel('priority', [['high', 'High'], ['normal', 'Normal'], ['low', 'Low']], w.priority)}</label>${PICK}${price(w, 'most', 'Most you’d pay')}<label class="wide">Notes<textarea data-f="note" rows="2" maxlength="1000">${esc(w.note || '')}</textarea></label>${ownPhoto(w)}</form>` : ''}
    ${byId.has(id) && host.listings !== false ? `<p style="margin:14px 0 0"><button data-want="${esc(id)}">Compare listings for this</button></p>` : ''}<div id="sheet-facts" style="margin-top:10px">${sheetFacts || (s ? `<p class="dim">${esc(s.notes)} <a href="${esc(s.url)}" target="_blank" rel="noopener">Source</a></p>` : '')}</div></div>`
    if ((o || w)?.photo) offerBack(id)
  }
  const photoBack = (pid, id) => inTurn(async () => { take(await call('/api/photo', { profile: pid, item: id, back: true })); if (sheetId === id) sheetDraw(); draw() })
  // A replaced photo is kept for a day, and only offered while it is really still there.
  async function offerBack(id) { if (!live || !rec(id)) return; const pid = P.id, r = await call('/api/photo/earlier', { profile: pid, item: id }).catch(() => ({})); const b = $('sheet').querySelector('[data-a=photoback]'); if (b && r.photo && sheetId === id && P.id === pid) b.hidden = false }
  async function sheetSave(e) {
    const t = e.target, id = sheetId, pid = P.id, here = () => sheetId === id && P.id === pid && $('sheet').open; $('sheet-err').textContent = ''       // the person can close this, or change profile, before a large photo has been read
    try {
      if (t.id === 'own-photo') { if (!t.files[0]) return; const img = await new Promise((y, x) => { const r = new FileReader; r.onload = () => y(r.result); r.onerror = () => x(Error('That photo could not be read.')); r.readAsDataURL(t.files[0]) }); t.value = ''; return await inTurn(async () => { const q = inPlay(pid), had = (q.owned[id] || q.wanted[id])?.photo; take(await call('/api/photo', { profile: pid, item: id, images: [img] })); if (here()) sheetDraw(); draw(); if (had && live) toast('Photo replaced', () => photoBack(pid, id)) }) }
      if (t.dataset.binder) { const on = t.checked, bid = t.dataset.binder; return await inTurn(async () => { const b = inPlay(pid).binders.find(x => x.id === bid); if (!b) return; const slots = on ? [...b.slots.filter(x => x !== id), id] : b.slots.map(x => x === id ? null : x); take(await call('/api/binder', { profile: pid, binder: { ...b, slots }, was: b })); draw() }) }
      const form = t.closest('form'); if (form) await keep(form, id)
    } catch (x) { if (here()) $('sheet-err').textContent = x.message; else toast(x.message) }
  }
  // Saves the fields that were changed here and leaves the others as they are now, in case another window changed them.
  const first = x => x.tagName === 'SELECT' ? ([...x.options].find(o => o.defaultSelected) || x.options[0]).value : x.defaultValue
  const typed = v => { const p = /[a-z]/i.test(v) ? null : Core.price(v); return p ? String(p[0]) : v }       // "1,200" and "¥500" are numbers too
  function changed(form) { return [...form.querySelectorAll('[data-f]')].filter(x => x.value !== (x.kept ?? first(x))) }
  const tidy = (f, v) => ['paid', 'value', 'most'].includes(f) ? typed(v.trim()) : v.trim()
  async function keep(form, id) {
    const [k, pid] = form.dataset.of.split(' '), put = changed(form).map(x => [x, x.value]); if (!put.length) return jot(form)
    await inTurn(async () => {
      const p = inPlay(pid), was = plain(p[k][id]); if (!was) return; const r = { ...was }; for (const [x, v] of put) r[x.dataset.f] = tidy(x.dataset.f, v)
      await typedIn(p, k, id, r); for (const [x, v] of put) x.kept = v; const g = $('sheet').querySelector('form'); jot(g?.dataset.of === form.dataset.of ? g : form); draw()
    })
  }
  const typedIn = async (p, k, id, r) => { const both = { owned: plain(p.owned[id]), wanted: plain(p.wanted[id]) }; take(await call('/api/mark', { profile: p.id, item: id, ...both, [k]: r, was: both, over: true })) }
  // Saving takes a moment, and a page that is reloaded or closed doesn't wait for it. So what is being typed is also written down at once, next to what was there before, until it has been saved.
  const JOT = 'typed ', lineEnds = v => String(v).replace(/\r\n?/g, '\n'), stands = (r, f) => lineEnds(r[f] ?? { qty: 1, keep: 1, currency: 'JPY', priority: 'normal' }[f] ?? '')
  function jot(form) {
    if (!live) return; const d = Object.fromEntries(changed(form).map(x => [x.dataset.f, [x.kept == null ? first(x) : tidy(x.dataset.f, x.kept), x.value]]))
    try { Object.keys(d).length ? localStorage.setItem(JOT + form.dataset.of, JSON.stringify(d)) : localStorage.removeItem(JOT + form.dataset.of) } catch { }
  }
  // What was written down and isn't saved yet: field to text. clash: it was changed somewhere else since.
  function jotted(of, r) {
    let d; try { d = JSON.parse(localStorage.getItem(JOT + of)) } catch { } if (!d) return null
    const left = Object.entries(d).filter(([f, [, v]]) => stands(r, f) !== lineEnds(tidy(f, v))); if (!left.length) { try { localStorage.removeItem(JOT + of) } catch { } return null }
    return { put: left.map(([f, [, v]]) => [f, v]), clash: left.filter(([f, [was]]) => stands(r, f) !== lineEnds(was)).map(([f]) => f) }
  }
  // When the page opens, saves what was being typed when it closed. Anything that can't be saved as it is waits in its item.
  async function recover() {
    let keys = [], n = 0; try { keys = Object.keys(localStorage).filter(k => k.startsWith(JOT)) } catch { }
    for (const key of keys) {
      const of = key.slice(JOT.length), [k, pid, id] = of.split(' '), p = profs.find(x => x.id === pid), r = p?.[k]?.[id]; if (!r) { localStorage.removeItem(key); continue }
      const d = jotted(of, r); if (!d || d.clash.length) continue
      try { await typedIn(p, k, id, { ...r, ...Object.fromEntries(d.put.map(([f, v]) => [f, tidy(f, v)])) }); localStorage.removeItem(key); n++ } catch { }
    }
    return n
  }
  // A phone can close a page in the background without warning, so whatever is being typed is saved as soon as the page is left.
  const leaving = () => { const f = $('sheet').open && document.activeElement?.closest?.('#sheet form'); if (f) keep(f, sheetId).catch(() => { }) }

  const dexes = t => t.split(/[,/]/).map(x => x.trim()).filter(Boolean).map(x => { const y = pokemon(x); if (!y) throw Error(`No Pokémon called “${x}”.`); return y })
  // ---- binders --------------------------------------------------------------------------------------
  // Laying out a binder with thousands of missing items is slow, so it is done once for each change to the collection, the catalogue or the binder's rules.
  let laid = {}
  const lay = b => { if (laid.P !== P || laid.items !== items) laid = { P, items, by: new Map }; const key = JSON.stringify({ ...b, id: 0, name: 0, colour: 0, look: 0 }); let x = laid.by.get(key); if (!x) { if (laid.by.size > 60) laid.by.clear(); laid.by.set(key, x = Core.layout(b, mine(), wants(), items, names)) } return x }
  const ids = x => x.map(i => i ? i.id : null)
  const blank = { name: '', colour: 'blue', pockets: 9, cols: 3, missing: false, picks: {}, fill: 'auto', sort: 'dex', desc: false, breaks: false, wanted: false, rule: {}, slots: [] }
  const lines = () => lines.all ||= new Map(tally(items, 'line'))
  const product = (name, line, colour, o = {}) => ({ name, colour, sort: 'set', breaks: true, missing: [].concat(line).reduce((a, l) => a + (lines().get(l) || 0), 0) <= 1000, rule: { line: [].concat(line) }, ...o })
  const PRESETS = () => PRESETS.all ||= [
    ['Your whole collection', [{ name: 'One of every Pokémon', fill: 'dex', breaks: true, wanted: true, colour: 'red' }, { name: 'Pokédex order' }, { name: 'By year of release', sort: 'year', breaks: true, colour: 'red' }, { name: 'By product type', sort: 'kind', breaks: true, colour: 'green' }, { name: 'Duplicates', rule: { spare: true }, colour: 'slate' }]],
    ['One product', [product('Topsun', 'Topsun', 'blue'), product('Carddass', 'Carddass', 'green'), product('Sealdass', 'Sealdass', 'violet'), product('Meiji', 'Meiji', 'gold'), product('Seal gum', 'Seal gum', 'red'), product('Amada and Ensky', 'Amada and Ensky', 'violet'), product('Bread stickers', '', 'gold', { missing: false, rule: { set: ['Daiichi Pan bread stickers'] } }), product('Trading Card Game', 'Pokémon Trading Card Game', 'blue', { missing: false }), product('Japanese promos', 'Japanese card game promos', 'slate')]],
    ['More products', [product('PokéPark', 'PokéPark', 'green'), product('Topps', 'Topps', 'red'), product('Merlin', 'Merlin', 'blue'), product('Panini', 'Panini', 'gold'), product('Artbox', 'Artbox', 'violet'), product('Lamincards', 'Lamincards', 'slate'), product('Burger King', 'Burger King', 'red'), product('Tazos and coins', ['Tazos', 'Battling coins'], 'gold'), product('Arcade pieces', 'Arcade games', 'blue'), product('Playing cards', 'Playing cards and hanafuda', 'red'), product('Scratch cards', 'Tomy scratch cards', 'violet'), product('Capsule toys', 'Capsule toys', 'gold', { pockets: 4, cols: 2 }), product('Plush', 'Plush toys', 'green', { pockets: 4, cols: 2 }), product('Figures and toys', ['Figures and models', 'Toys'], 'slate', { pockets: 4, cols: 2 })]]]
  // ---- how a binder looks. The same choices are checked in finder/profiles.py (LOOK).
  const LOOKS = { pattern: { plain: 'Plain', dots: 'Dots', stripes: 'Stripes', checks: 'Checks', rings: 'Rings', band: 'Band' }, cover: { fan: 'The first three items', one: 'One item I choose', title: 'Only the name' }, paper: { auto: 'Match the app', white: 'White', cream: 'Cream', black: 'Black', tint: 'A tint of the binder’s colour' }, pocket: { soft: 'Shaded', line: 'Outlined', none: 'No pockets, just items' } }
  const look = b => ({ pattern: 'plain', cover: 'fan', paper: 'auto', pocket: 'soft', front: null, names: false, note: '', ...b.look }), coverClass = b => `cover c-${esc(b.colour)} p-${esc(look(b).pattern)}`, pageClass = b => `spread c-${esc(b.colour)} paper-${esc(look(b).paper)} pk-${esc(look(b).pocket)}`
  const front = (b, x) => { const f = look(b).front; return x.find(i => i.id === f) || x.find(i => !i.ghost) }
  const coverIn = (b, x, foot) => { const l = look(b), one = l.cover === 'one' && front(b, x); return `<span><b>${esc(b.name)}</b>${l.note ? `<span class="sub">${esc(l.note)}</span>` : ''}</span><span>${l.cover === 'title' ? '' : one ? `<span class="one">${tile(one, { mini: 1 })}</span>` : `<span class="fan">${[...x.filter(i => !i.ghost), ...x.filter(i => i.ghost)].slice(0, 3).map(i => tile(i, { mini: 1 })).join('')}</span>`}<p>${foot}</p></span>` }
  const named = (b, i) => look(b).names ? `<span class="nm">${esc(i.title)}</span>` : ''
  function editLook(b) {
    const x = lay(b).filter(Boolean), l = look(b), sel = (k, lab) => `<label>${lab}<select name="${k}">${Object.entries(LOOKS[k]).map(([v, t]) => opt(v, t, v === l[k])).join('')}</select></label>`
    $('dlg').innerHTML = `<form class="dlg" id="lform"><div class="top"><h2>Design ${esc(b.name)}</h2><button type="button" class="x" data-a="close" aria-label="Close">×</button></div><div class="looks"><div id="lookcover" aria-hidden="true"></div><div id="lookpage" aria-hidden="true"></div></div>${swatches(b.colour)}
    <div class="form" style="margin:0 0 12px">${sel('pattern', 'Cover pattern')}${sel('cover', 'On the cover')}<div class="wide" id="frontbox"><button type="button" data-a="pickfront">Choose the cover item</button> <span class="dim" id="frontname"></span></div><label class="wide">A line under the name<input name="note" maxlength="120" autocomplete="off" value="${esc(l.note)}" placeholder="e.g. Started in 1997"></label>${sel('paper', 'Page colour')}${sel('pocket', 'Pockets')}</div><label class="check"><input type="checkbox" name="names"${l.names ? ' checked' : ''}>Show each item’s name under it</label><p class="err" id="l-err" role="alert"></p><button class="main">Save design</button> <button type="button" data-a="plainlook">Back to standard</button></form>`
    const f = $('lform'), g = k => f.elements[k].value, read = () => ({ ...b, colour: g('colour'), look: { ...l, pattern: g('pattern'), cover: g('cover'), paper: g('paper'), pocket: g('pocket'), names: f.elements.names.checked, note: g('note').trim() } })
    const show = () => { const d = editLook.draft = read(), k = cols(d), some = Array.from({ length: k * Math.min(2, d.pockets / k) }, (_, n) => x[n]); $('frontbox').hidden = d.look.cover !== 'one' || !x.length; $('frontname').textContent = front(d, x)?.title || ''
      $('lookcover').innerHTML = `<div class="${coverClass(d)}">${coverIn(d, x, many(x.filter(i => !i.ghost).length, 'item'))}</div>`; $('lookpage').innerHTML = `<div class="${pageClass(d)}" style="--n:1"><div class="leaf"><div class="pk" style="--cols:${+k}">${some.map(i => i ? `<div class="pocket">${tile(i, { mini: 1 })}${named(d, i)}</div>` : '<div class="pocket none"></div>').join('')}</div></div></div>` }
    f.oninput = show; show(); f.onsubmit = async e => { e.preventDefault(); try { const { colour, look } = read(), profile = P.id; await inTurn(async () => { const now = inPlay(profile).binders.find(y => y.id === b.id); take(await call('/api/binder', { profile, binder: { ...now || b, colour, look }, was: now })) }); $('dlg').close(); draw() } catch (y) { $('l-err').textContent = y.message } }
    if (!$('dlg').open) $('dlg').showModal()
  }
  // ---- first use: what do you collect? Each answer becomes a binder. Shown above the search until there is something to show, or it is skipped.
  const W = { picks: new Set, poke: '', done: false }; try { W.done = !!localStorage.getItem('welcomed') } catch { }
  const COLLECT = [['Trading Card Game', 'Official TCG cards'], ['Japanese promos', 'Japanese promo cards'], ['Topsun'], ['Carddass'], ['Sealdass'], ['Meiji'], ['Bread stickers'], ['Amada and Ensky', 'Amada and Ensky stickers'], ['PokéPark'], ['Topps'], ['Tazos and coins'], ['Arcade pieces'], ['Capsule toys'], ['Plush'], ['Figures and toys']]
  function welcome() {
    const e = $('welcome'), on = live && !W.done && !P.binders.length && ![P.owned, P.wanted, P.custom || {}].some(x => Object.keys(x).length); e.hidden = !on; if (!on) { e.innerHTML = ''; return }
    if (!e.innerHTML) e.innerHTML = `<h2>What do you collect?</h2><p>Pick as many as you like. Each one becomes a binder that fills itself as you add items.</p><div class="chips">${COLLECT.map(([k, t]) => `<button data-a="wpick" data-id="${esc(k)}" aria-pressed="false">${Shell.icon('check')}${esc(t || k)}</button>`).join('')}<button data-a="wpick" data-id="One of every Pokémon" aria-pressed="false">${Shell.icon('check')}One of every Pokémon</button></div>
    <label>A favourite Pokémon (optional)<input id="w-poke"${TYPED} list="dexlist" autocomplete="off" placeholder="Name or Pokédex number"></label><p class="err" id="w-err" role="alert"></p><div class="chips"><button class="main" data-a="wgo">Set up my binders</button><button data-a="wskip">Skip, just let me search</button></div>`
  }
  const welcomed = () => { W.done = true; try { localStorage.setItem('welcomed', '1') } catch { } }
  async function setUp() {
    const typed = $('w-poke').value.trim(), dex = pokemon(typed), say = t => { $('w-err').textContent = t }; if (typed && !dex) return say(`No Pokémon called “${typed}”. Pick one from the list, or use its Pokédex number.`)
    const all = PRESETS().flatMap(([, l]) => l), make = [...W.picks].map(k => all.find(p => p.name === k)); if (dex) make.unshift({ name: names[dex - 1], colour: 'gold', sort: 'year', wanted: true, rule: { dex: [dex] } }); if (!make.length) return say('Pick at least one, or skip this.')
    const b = document.querySelector('[data-a=wgo]'); b.disabled = true; try { for (const m of make) take(await call('/api/binder', { profile: P.id, binder: { ...blank, ...m } })) } finally { b.disabled = false }
    welcomed(); W.picks.clear(); go('binders'); toast(`${make.length === 1 ? 'Your binder is' : `Your ${n(make.length)} binders are`} ready. Next, search for something you own and press “I have this”.`)
  }
  function binders() {
    if (open && P.binders.some(b => b.id === open)) return binder(); open = null
    $('binders').innerHTML = `<div class="top" style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center"><h2 style="margin:0">Binders</h2><button class="main" data-a="newbinder">New binder</button></div>${P.binders.length ? '' : '<p>A binder shows your items in pockets. It can fill and sort itself as your collection grows, or you can place each item yourself.</p>'}
    <div class="shelf">${P.binders.map(b => { const x = lay(b).filter(Boolean), got = x.filter(i => !i.ghost).length, whole = b.missing || b.fill === 'dex'; return `<button class="${coverClass(b)}" data-a="open" data-id="${esc(b.id)}">${coverIn(b, x, whole ? `${n(got)} of ${n(x.length)}` : many(got, 'item') + (x.length > got ? `, ${n(x.length - got)} wanted` : ''))}</button>` }).join('')}</div>
    <div class="sec"><h3>Start from a preset</h3><p class="dim">You can change anything about it before you create it.</p>${PRESETS().map(([h, all], g) => `<h4>${h}</h4><div class="chips">${all.map((q, k) => `<button data-a="preset" data-id="${g}" data-at="${k}">${esc(q.name)}</button>`).join('')}</div>`).join('')}</div>`
  }
  const wide = matchMedia('(min-width:960px)'), cols = b => b.cols || ({ 4: 2, 9: 3, 12: 4 })[b.pockets]
  function binder() {
    const b = P.binders.find(x => x.id === open), x = lay(b), dex = b.fill === 'dex', hand = !dex && b.sort === 'hand', per = b.pockets, spare = b.fill === 'hand' || hand && moving !== null, pages = Math.max(1, Math.ceil((x.length + (spare ? 1 : 0)) / per)), step = wide.matches ? 2 : 1
    page = Math.min(Math.max(0, page), pages - 1); page -= page % step; const got = x.filter(i => i && !i.ghost).length, need = x.filter(i => i?.ghost && !i.gap).length, total = x.filter(Boolean).length
    const pocket = at => { const i = x[at]; const el = hand ? 'div role="button" tabindex="0"' : 'button'; return i ? `<${el} class="pocket${picked === at ? ' sel' : ''}" data-a="pocket" data-at="${at}" data-id="${esc(i.id || '')}"${i.slot ? ` data-slot="${i.slot}"` : ''}${hand ? ' draggable="true"' : ''} aria-label="${esc(i.title)}${i.gap ? ', not in your collection' : i.ghost ? ', on your wishlist' : ''}">${tile(i)}${named(b, i)}</${el.split(' ')[0]}>` : `<button class="pocket none" data-a="pocket" data-at="${at}" aria-label="Empty pocket"${b.fill === 'hand' && hand || moving !== null ? '' : ' disabled'}>${b.fill === 'hand' && hand && moving === null ? '+' : ''}</button>` }
    const leaf = p => p >= pages ? '<div class="leaf"></div>' : `<div class="leaf"><div class="pk" style="--cols:${+cols(b)}">${Array.from({ length: per }, (_, k) => pocket(p * per + k)).join('')}</div><p><span>${esc(Core.label(b, x.slice(p * per, p * per + per)))}</span><span>Page ${p + 1}</span></p></div>`
    $('binders').innerHTML = `<button class="quiet" data-a="shelf">All binders</button><div class="tools"><div class="gap"><h2 style="margin:0">${esc(b.name)}</h2><span class="dim">${dex ? `${n(got)} of ${n(total)} Pokémon` : b.missing ? `${n(got)} of ${n(total)}` : many(got, 'item')}${need ? `, ${n(need)} on your wishlist (dashed)` : ''}. ${b.fill === 'hand' ? 'You choose what goes in.' : 'Fills itself from your collection.'}</span></div>
    ${dex ? '' : `<label>Order<select id="b-sort">${['dex', 'pokemon', 'name', 'number', 'year', 'kind', 'set', 'added', 'hand'].map(s => opt(s, s === 'hand' ? 'My own order' : SORT[s], b.sort === s)).join('')}</select></label>`}${dex ? '' : hand ? `<button data-a="move" aria-pressed="${moving !== null}" class="${moving !== null ? 'main' : ''}">${moving !== null ? 'Done moving' : 'Move items'}</button>` : `<button data-a="bdesc">${way(b.sort, b.desc)}</button>`}${b.fill === 'hand' ? '<button data-a="fill">Add items</button>' : ''}<button data-a="design">Design</button><button data-a="editbinder">Edit</button></div>
    ${moving !== null ? `<p role="status">${picked === null ? 'Choose the item to move.' : 'Now choose the pocket it goes in. The two swap places. You can turn the page first.'}</p>` : ''}${!x.length ? `<p>${b.fill === 'auto' ? 'Nothing in your collection fits this binder yet.' : 'This binder is empty. Add items from your collection.'}</p>` : ''}
    <div class="${pageClass(b)}" style="--n:${step}">${Array.from({ length: step }, (_, k) => leaf(page + k)).join('')}</div><div class="turn"><button data-a="turn" data-id="-${step}"${page ? '' : ' disabled'}>Previous</button><span>${step === 2 && page + 2 <= pages ? `Pages ${page + 1} and ${page + 2}` : `Page ${page + 1}`} of ${n(pages)}</span><button data-a="turn" data-id="${step}"${page + step < pages ? '' : ' disabled'}>Next</button></div>`
  }
  const cur = () => P.binders.find(b => b.id === open)
  // Changes the open binder. make gets it as it is when its turn comes, so two quick taps both count.
  const put = (make, say) => { const profile = P.id, id = open; return guard(() => inTurn(async () => { const old = inPlay(profile).binders.find(b => b.id === id), b = old && make(old); if (!b) return; const q = take(await call('/api/binder', { profile, binder: b, was: old })), now = q.binders.find(x => x.id === id); draw(); if (say) toast(say, () => inTurn(async () => { take(await call('/api/binder', { profile, binder: old, was: now })); draw() })) })) }
  const swap = (a, z) => { picked = null; return a === z ? draw() : put(b => ({ ...b, slots: Core.swap(ids(lay(b)), a, z) })) }
  // Placing in an item's slot list must start from what is on screen, or a pocket that only looks empty could be overwritten.
  function choose(at, q = '') {
    const b = cur(), inb = new Set(b.slots); pickFrom(`Add to ${b.name}`, 'Search your collection', [...mine(), ...(b.wanted ? wants() : [])].filter(i => !inb.has(i.id)), q, 'dex', 'place', at, 'Everything in your collection is already in this binder.')
  }
  function pickFrom(head, label, its, q, sort, act, at, none) {
    $('dlg').innerHTML = `<div class="dlg"><div class="top"><h2>${esc(head)}</h2><button class="x" data-a="close" aria-label="Close">×</button></div><label>${label}<input id="pickq" type="search"${TYPED} enterkeyhint="search" autocomplete="off" value="${esc(q)}"></label><div id="pickout"></div></div>`
    const show = () => { const x = Core.search(its, { q: $('pickq').value, sort }); found.pick = x; $('pickout').innerHTML = (act === 'place' && at < 0 && x.length > 1 ? `<p><button data-a="placeall">Add all ${n(x.length)}</button></p>` : '') + x.slice(0, 40).map(i => `<div class="hit">${tile(i, { mini: 1 })}<div><h3>${esc(i.title)}</h3><p>${meta(i)}</p></div><div class="acts"><button data-a="${act}" data-id="${esc(i.id)}" data-at="${at}">Choose</button></div></div>`).join('') + (x.length > 40 ? `<p class="dim">${n(x.length - 40)} more. Search to narrow them down.</p>` : '') || `<p>${esc($('pickq').value ? 'Nothing fits those words.' : none)}</p>` }
    $('pickq').oninput = show; show(); if (!$('dlg').open) $('dlg').showModal()
  }
  const swatches = on => `<fieldset><legend>Colour</legend><div class="sw">${COLOURS.map(c => `<label class="c-${c}"><input type="radio" name="colour" value="${c}"${c === on ? ' checked' : ''}><span></span><span class="vh">${c}</span></label>`).join('')}</div></fieldset>`
  function editBinder(b) {
    const all = every(), r = b.rule || {}, li = v => [].concat(v || []).filter(Boolean), M = { kind: li(r.kind), line: li(r.line), set: li(r.set) }, size = `${cols(b)}x${b.pockets / cols(b)}`, std = ['2x2', '3x3', '4x3', '4x4']
    // Several brands, types or sets can go in one binder. Sets follow the brands already chosen.
    const multi = (k, lab) => { const from = k === 'set' && M.line.length ? all.filter(i => M.line.includes(i.line)) : all, left = Core.az([...new Set(from.map(i => i[k]).filter(Boolean))].filter(v => !M[k].includes(v))); return `<label>${lab}<select data-multi="${k}">${opt('', M[k].length ? 'Add another' : 'Any')}${left.map(v => opt(v, v)).join('')}</select></label>${M[k].length ? `<div class="chips picked">${M[k].map(v => `<button type="button" data-drop="${k}" data-v="${esc(v)}" aria-label="Remove ${esc(v)}">${esc(v)} ×</button>`).join('')}</div>` : ''}` }
    $('dlg').innerHTML = `<form class="dlg" id="bform"><div class="top"><h2>${b.id ? 'Edit binder' : 'New binder'}</h2><button type="button" class="x" data-a="close" aria-label="Close">×</button></div><label>Name<input name="name" maxlength="60" required value="${esc(b.name)}"></label>${swatches(b.colour)}
    <label>What goes in<select name="fill">${opt('auto', 'Everything in my collection that fits', b.fill === 'auto')}${opt('dex', 'One of every Pokémon', b.fill === 'dex')}${opt('hand', 'Only what I place', b.fill === 'hand')}</select></label><div id="rules" class="form" style="margin:0 0 12px">${['line', 'kind', 'set'].map(k => `<div data-box="${k}"${k === 'set' ? ' class="wide"' : ''}></div>`).join('')}<label class="wide">Pokémon<input name="poke"${TYPED} autocomplete="off" value="${esc(li(r.dex).map(d => names[d - 1]).join(', '))}" placeholder="Any, or names separated by commas"></label></div><details id="morerules"${['dex_from', 'dex_to', 'q', 'year_from', 'year_to'].some(k => r[k]) ? ' open' : ''}><summary>Narrow it by number, words or year</summary><div class="form" style="margin:8px 0 12px"><label>Pokédex from<input name="dex_from" inputmode="numeric" maxlength="4" value="${esc(r.dex_from || '')}"></label><label>Pokédex to<input name="dex_to" inputmode="numeric" maxlength="4" value="${esc(r.dex_to || '')}"></label><label class="wide">Words in the name<input name="q" autocomplete="off" maxlength="200" value="${esc(r.q || '')}" placeholder="e.g. prism"></label><label>Year from<input name="year_from" inputmode="numeric" maxlength="4" value="${esc(r.year_from || '')}"></label><label>Year to<input name="year_to" inputmode="numeric" maxlength="4" value="${esc(r.year_to || '')}"></label></div></details>
    <div class="form" style="margin:0"><label id="orderbox">Order<select name="sort">${['dex', 'pokemon', 'name', 'number', 'year', 'kind', 'set', 'added', 'hand'].map(s => opt(s, s === 'hand' ? 'My own order' : SORT[s], b.sort === s)).join('')}</select></label><label>Pockets on a page<select name="size">${std.map(s => opt(s, `${s[0] * s[2]} (${s.replace('x', ' by ')})`, s === size)).join('')}${opt('own', 'Choose my own', !std.includes(size))}</select></label><label data-own>Pockets across<input name="cols" inputmode="numeric" maxlength="1" value="${+cols(b)}"></label><label data-own>Rows<input name="rows" inputmode="numeric" maxlength="1" value="${b.pockets / cols(b)}"></label></div>
    <label class="check"><input type="checkbox" name="breaks"${b.breaks ? ' checked' : ''}>Start a new page for each region, letter, year, type or set</label><label class="check"><input type="checkbox" name="wanted"${b.wanted ? ' checked' : ''}>Show wishlist items as dashed pockets</label><label class="check" id="missbox"><input type="checkbox" name="missing"${b.missing ? ' checked' : ''}>Show everything I’m missing as faded pockets</label><label class="check" id="sparebox"><input type="checkbox" name="spare"${r.spare ? ' checked' : ''}>Only items I have spare copies of</label><p id="bcount" class="dim" aria-live="polite"></p><p class="err" id="b-err" role="alert"></p><button class="main">${b.id ? 'Save' : 'Create binder'}</button> ${b.id ? '<button type="button" data-a="copybinder">Make a copy</button> <button type="button" data-a="delbinder">Delete binder</button>' : ''}</form>`
    const f = $('bform'), read = () => { const g = k => f.elements[k].value.trim(), on = k => f.elements[k].checked, dex = dexes(g('poke')), fill = g('fill'), [cols, rows] = (g('size') === 'own' ? [g('cols'), g('rows')] : g('size').split('x')).map(Number)
      if (![cols, rows].every(x => x >= 1 && x <= 6)) throw Error('A page can have 1 to 6 pockets across and 1 to 6 rows.')
      const rule = { ...M, dex, q: g('q'), spare: on('spare') && fill !== 'hand' }; for (const [k, lo, hi, what] of [['dex_from', 1, names.length, 'Pokédex numbers'], ['dex_to', 1, names.length, 'Pokédex numbers'], ['year_from', 1990, 2100, 'Years'], ['year_to', 1990, 2100, 'Years']]) { const v = g(k); if (v && !(/^\d+$/.test(v) && +v >= lo && +v <= hi)) throw Error(`${what} go from ${lo} to ${hi}.`); rule[k] = v ? +v : null }
      if (rule.dex_to && !rule.dex_from) rule.dex_from = 1
      const missing = fill === 'auto' && on('missing') && !rule.spare; if (missing && !Core.narrow(rule)) throw Error('To show what you’re missing, first choose a brand, type, set or Pokémon.')
      return { ...b, name: g('name'), colour: g('colour'), fill, cols, pockets: cols * rows, sort: fill === 'dex' ? 'dex' : g('sort'), desc: fill !== 'dex' && b.desc, breaks: on('breaks'), wanted: on('wanted'), missing, rule }
    }
    const peek = () => { const fill = f.elements.fill.value; $('rules').hidden = $('morerules').hidden = $('sparebox').hidden = fill === 'hand'; $('orderbox').hidden = fill === 'dex'; $('missbox').hidden = fill !== 'auto' || f.elements.spare.checked; f.querySelectorAll('[data-own]').forEach(e => { e.hidden = f.elements.size.value !== 'own' }); try { const x = read(), l = lay(x); $('b-err').textContent = ''; $('bcount').textContent = x.fill === 'hand' ? 'You add the items after you create it.' : x.missing && !l.length ? 'The catalogue has nothing that fits yet. Items you add yourself will show up here.' : x.fill === 'dex' || x.missing ? `You have ${n(l.filter(i => i && !i.ghost).length)} of ${n(l.filter(Boolean).length)}, on ${many(Math.ceil(l.length / x.pockets), 'page')}.` : `${many(l.filter(Boolean).length, 'item')} on ${many(Math.ceil(l.length / x.pockets), 'page')} right now. New items that fit are added by themselves.` } catch (e) { $('bcount').textContent = ''; $('b-err').textContent = e.message } }
    const boxes = () => f.querySelectorAll('[data-box]').forEach(e => { const k = e.dataset.box; e.innerHTML = multi(k, { line: 'Brand or line', kind: 'Product type', set: 'Set' }[k]) }), again = k => { boxes(); peek(); f.querySelector(`[data-multi=${k}]`).focus() }
    f.addEventListener('change', e => { const k = e.target.dataset.multi; if (k && e.target.value) { M[k].push(e.target.value); again(k) } }); f.addEventListener('click', e => { const d = e.target.closest('[data-drop]')?.dataset; if (d) { M[d.drop] = M[d.drop].filter(v => v !== d.v); again(d.drop) } })
    boxes(); f.oninput = peek; peek(); f.onsubmit = async e => { e.preventDefault(); try { const x = read(), profile = P.id; let old; await inTurn(async () => { const p = inPlay(profile), now = b.id && p.binders.find(y => y.id === b.id); if (now) Object.assign(x, { slots: now.slots, picks: now.picks, look: now.look }); if (x.sort === 'hand' && b.sort !== 'hand' && b.id) x.slots = ids(lay({ ...x, sort: b.sort })); old = new Set(p.binders.map(y => y.id)); take(await call('/api/binder', { profile, binder: x, was: now || undefined })) }); open = x.id || P.binders.find(y => !old.has(y.id)).id; if (!x.id) page = 0; $('dlg').close(); draw() } catch (y) { $('b-err').textContent = y.message } }
    if (!$('dlg').open) $('dlg').showModal()
  }

  // ---- items the catalogue doesn't have -------------------------------------------------------------------
  const newId = () => Array.from({ length: 10 }, () => Math.floor(Math.random() * 16).toString(16)).join('')
  // d: what is known so far. id: an item to edit. photo: a picture to add with it.
  function editOwn(d = {}, id = '', photo = null) {
    const t = (k, lab, x = '') => `<label>${lab}<input name="${k}" autocomplete="off" value="${esc(d[k] ?? '')}" ${x}></label>`, dl = (i, l) => `<datalist id="${i}">${l.map(x => `<option value="${esc(x)}">`).join('')}</datalist>`
    $('dlg').innerHTML = `<form class="dlg" id="oform"><div class="top"><h2>${id ? 'Edit your item' : 'Add your own item'}</h2><button type="button" class="x" data-a="close" aria-label="Close">×</button></div>${id ? '' : '<p>For something the catalogue doesn’t have. Fill in what you know and leave the rest blank.</p>'}
    ${t('title', 'Name', 'required maxlength="300" placeholder="e.g. Shop display Pikachu"')}<div id="like" aria-live="polite"></div><div class="form" style="margin:0 0 12px"><label class="wide">Pokémon<input name="poke"${TYPED} autocomplete="off" value="${esc((d.dex || []).map(x => names[x - 1]).join(', '))}" placeholder="Names, separated by commas"></label><label>Product type<select name="kind">${kinds.map(k => opt(k, k, k === (d.kind || 'Other items'))).join('')}</select></label>${t('line', 'Brand or line', 'list="linelist" maxlength="60"')}${t('set', 'Set', 'maxlength="200"')}${t('number', 'Item number', 'maxlength="60"')}${t('year', 'Year of release', 'inputmode="numeric" maxlength="4"')}${t('lang', 'Language', 'list="langlist" maxlength="40"')}<label class="wide">Description<textarea name="note" rows="2" maxlength="1000">${esc(d.note || '')}</textarea></label></div>
    ${id ? '' : `<label>Add it to<select name="to">${opt('owned', 'My collection')}${opt('wanted', 'My wishlist')}</select></label>${photo ? `<label class="check"><input type="checkbox" name="photo" checked>Use my photo as its picture</label>` : ''}`}${dl('linelist', [...new Set([...items.map(i => i.line), 'Sealdass'])])}${dl('langlist', ['Japanese', 'English', 'Korean', 'Chinese', 'German', 'French', 'Italian', 'Spanish', 'Portuguese', 'Dutch', 'Indonesian'])}<p class="err" id="o-err" role="alert"></p><button class="main">${id ? 'Save' : 'Add item'}</button> ${id ? `<button type="button" data-a="delown" data-id="${esc(id)}">Delete item</button>` : ''}</form>`
    const f = $('oform'), g = k => f.elements[k].value.trim()
    let wait; const like = () => { if (id) return; const r = g('title') ? matching()({ name: g('title'), pokemon: '', dex: '', set: g('set'), line: '', number: g('number'), year: null, lang: '' }) : { options: [] }; $('like').innerHTML = r.options.length ? `<div class="rejbox" style="margin:0 0 12px"><b>Is it one of these?</b>${r.options.slice(0, 3).map(i => `<div class="hit">${tile(i, { mini: 1 })}<div><h3>${esc(i.title)}</h3><p>${meta(i)}</p></div><div class="acts"><button type="button" data-a="instead" data-id="${esc(i.id)}">${P.owned[i.id] ? '✓ In collection' : 'Use this'}</button></div></div>`).join('')}</div>` : '' }
    f.addEventListener('input', () => { clearTimeout(wait); wait = setTimeout(() => $('oform') === f && like(), 250) }); like()
    f.onsubmit = async e => {
      e.preventDefault(); const b = f.querySelector('.main'); b.disabled = true; try {
        const key = id || 'own-' + newId(), def = { title: g('title'), dex: dexes(g('poke')), note: g('note') }; for (const k of ['kind', 'line', 'set', 'number', 'year', 'lang']) def[k] = g(k)
        if (id) { await marks(p => [{ item: id, owned: plain(p.owned[id]), wanted: plain(p.wanted[id]) }], 'Item saved.', { [id]: def }) }
        else { const to = g('to'), pic = f.elements.photo?.checked; await marks(() => [{ item: key, owned: to === 'owned' ? {} : null, wanted: to === 'wanted' ? {} : null }], `Added to your ${to === 'owned' ? 'collection' : 'wishlist'}: ${def.title}`, { [key]: def }, pic ? photo : null) }
        $('dlg').close(); if ($('sheet').open) sheetDraw()
      } catch (x) { if ($('o-err')) $('o-err').textContent = x.message } finally { b.disabled = false }
    }
    if (!$('dlg').open) $('dlg').showModal()
  }
  const matching = () => match ||= Core.matcher(items, names, C.merged)

  // ---- photo results ------------------------------------------------------------------------------------------
  // index.html leaves a [data-acts] space under each result that could be the item.
  function photoActs() { const pic = shot(); document.querySelectorAll('#out [data-acts]').forEach(e => { const id = e.dataset.acts; e.innerHTML = acts(id) + (pic && rec(id) && !rec(id).photo ? `<button data-a="usephoto" data-id="${esc(id)}">Use my photo as its picture</button>` : '') }) }

  // ---- importing a list ------------------------------------------------------------------------------------------
  function importPage() {
    if (!imp) {
      if ($('i-text')) return        // a list being pasted or read is not started over
      $('import').innerHTML = `<button class="quiet" data-a="go" data-id="mine">My collection</button><h2>Import a list</h2><p style="max-width:68ch">Use a spreadsheet, or paste a list with one item on each line. You check every match before anything is added.</p>
      <div class="two" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))"><div><div class="drop"><p><b>Choose a spreadsheet</b><br><small>${live ? 'Excel (.xlsx) or CSV' : 'CSV. The app on your computer also reads Excel files.'}</small></p><input type="file" id="i-file" aria-label="Spreadsheet" accept=".csv,.tsv,.txt${live ? ',.xlsx' : ''}"></div><p class="dim">Useful columns: Name, Pokémon, Set, Number, Year, Copies, Condition, Price paid, Currency, Date and Notes. Only a name is needed. A column headed “Have or want” can hold both.</p></div>
      <div><label>Or paste a list<textarea id="i-text"${TYPED} rows="7" placeholder="Topsun Charizard 6, blue back&#10;Carddass Part 1 Pikachu, green version"></textarea></label><label>These are items I<select id="i-list">${opt('owned', 'have')}${opt('wanted', 'want')}</select></label><button class="main" data-a="readlist">Read the list</button></div></div><p id="i-wait" role="status"></p><p class="err" id="i-err" role="alert"></p>`; return
    }
    const r = imp.recs, un = r.filter(x => !x.pick), none = un.filter(x => x.state === 'none').length, ready = r.length - un.length, F = { all: 'All', sure: 'Matched', choose: 'Needs your choice', none: 'Not in the catalogue', have: 'Already added' }, count = k => k === 'all' ? r.length : r.filter(x => x.state === k).length, shownRows = r.map((x, i) => [x, i]).filter(([x]) => imp.f === 'all' || x.state === imp.f)
    $('import').innerHTML = `<button class="quiet" data-a="restart">Start again</button><h2>${esc(many(r.length, 'row'))} read</h2><p class="dim">${imp.note ? esc(imp.note) + ' ' : ''}Only a match that fits every word is chosen for you. The rest are left for you to pick.</p>
    ${imp.rows[0].length > 1 ? `<details${imp.head ? '' : ' open'}><summary>What each column means</summary><div class="form" style="grid-template-columns:repeat(auto-fill,minmax(180px,1fr));margin:8px 0 16px">${imp.map.map((m, i) => `<label>${esc(imp.head ? imp.rows[0][i] || `Column ${i + 1}` : imp.rows[0][i] || `Column ${i + 1}`)}<select data-col="${i}">${opt('', 'Ignore')}${Object.entries(Core.FIELDS).map(([k, v]) => opt(k, v, k === m)).join('')}</select></label>`).join('')}</div></details>` : ''}
    <p id="i-wait" role="status"></p><p class="err" id="i-err" role="alert"></p><div class="chips">${Object.keys(F).filter(k => k === 'all' || count(k)).map(k => `<button data-a="ifilter" data-id="${k}" aria-pressed="${imp.f === k}">${F[k]} ${n(count(k))}</button>`).join('')}</div>${none ? `<p><button data-a="ownall">Add the ${n(none)} not in the catalogue as my own items</button></p>` : ''}
    ${shownRows.slice(0, imp.show).map(([x, i]) => { const o = [...x.options]; if (x.extra) o.unshift(x.extra); return `<div class="irow"><div><b>${esc(x.rec.text)}</b><p class="dim">${[x.rec.list === 'wanted' ? 'Want' : 'Have', x.rec.qty > 1 ? `${x.rec.qty} copies` : '', x.rec.condition, x.rec.paid != null ? money(x.rec.paid, x.rec.currency || 'JPY') + (x.rec.currency ? '' : ' (no currency given)') : '', x.rec.acquired].filter(Boolean).map(esc).join(' · ')}${x.rec.bad.length ? `<br><span class="probable">Couldn’t read ${esc(x.rec.bad.join(', '))}. Kept in the notes.</span>` : ''}${x.rec.note.length > 1000 ? '<br><span class="probable">The notes are longer than 1,000 characters. Only the start is kept.</span>' : ''}</p></div>
      <div><label><span class="vh">Match for ${esc(x.rec.text)}</span><select data-row="${i}">${opt('', x.state === 'have' ? 'Skip, it’s already added' : x.state === 'none' ? 'Nothing found. Skip' : 'Choose, or skip', !x.pick)}${o.map(y => opt(y.id, y.title + (x.state === 'have' ? ' (replace its details)' : ''), y.id === x.pick)).join('')}${opt('own', 'Add as my own item', x.pick === 'own')}</select></label>${x.more ? `<small>${n(x.more)} more could fit. </small>` : ''}<button class="quiet" data-a="ifind" data-id="${i}">Search the catalogue</button></div></div>` }).join('')}
    ${shownRows.length > imp.show ? `<p><button data-a="imore">Show ${n(Math.min(100, shownRows.length - imp.show))} more</button></p>` : ''}<div class="stick"><b>${n(ready)} of ${n(r.length)} ready</b><button class="main" data-a="iadd"${ready ? '' : ' disabled'}>Add ${many(ready, 'row')}</button></div>`
  }
  // Matches every row of m, stopping now and then so the page stays usable. False when a newer list or profile took its place.
  let judging = null
  async function judge(m) {
    const me = judging = {}, who = P, wait = $('i-wait'); if (wait) wait.textContent = 'Reading the list…'; await breath(); await host.all?.()        // the whole catalogue, or its cards would come out as not found
    const f = matching(), recs = Core.records(m.head ? m.rows.slice(1) : m.rows, m.map, { today: today(), list: m.list }), out = [], owns = new Map(Object.entries(P.custom || {}).reverse().map(x => [Core.norm(x[1].title), x])); let t = performance.now()
    const one = rec => { const m = f(rec), id = m.state === 'sure' && m.options[0].id, own = owns.get(Core.norm(rec.name)), dup = id && (P.owned[id] || rec.list === 'wanted' && P.wanted[id]); return own && !id ? { rec, state: 'have', options: [ownItem(...own)], pick: '' } : { rec, ...m, state: dup ? 'have' : m.state, pick: id && !dup ? id : '' } }
    for (const rec of recs) { out.push(one(rec)); if (performance.now() - t > 80) { if (wait) wait.textContent = `Matched ${n(out.length)} of ${n(recs.length)} rows…`; await breath(); if (judging !== me || P.id !== who.id) return false; t = performance.now() } }
    if (judging !== me || P.id !== who.id) return false; m.recs = out; return true
  }
  async function readList(rows, note = '') {
    if (rows.length > 5000) throw Error('Import up to 5,000 rows at a time.'); if (!rows.length) throw Error('There is nothing to read in that list.')
    const wide = Math.max(...rows.map(r => r.length)); rows = rows.map(r => [...r, ...Array(wide - r.length).fill('')]); const c = Core.columns(rows); if (c.head && rows.length < 2) throw Error('That list has headings but no items.')
    const m = { rows, ...c, note, list: $('i-list').value, f: 'all', show: 100, recs: [] }; try { if (!await judge(m)) return } finally { if ($('i-wait')) $('i-wait').textContent = '' } imp = m; draw(); if (view === 'import') scrollTo(0, 0)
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
        if (!id) { own.set(key, id = 'own-' + newId()); const p = [...new Set((r.pokemon || r.dex).split(/[,/]/).map(pokemon).filter(Boolean))].slice(0, 20); custom[id] = { title: t, dex: p.length ? p : Core.dexIn(t, names).slice(0, 20), kind: kinds.find(k => r.kind && Core.norm(k).startsWith(Core.norm(r.kind).replace(/s$/, ''))) || 'Other items', line: r.line.slice(0, 60), set: r.set.slice(0, 200), number: r.number.slice(0, 60), year: r.year >= 1990 && r.year <= new Date().getFullYear() + 1 ? r.year : null, lang: r.lang.slice(0, 40) } }
      }
      if (!by.has(id)) by.set(id, {}); const both = by.get(id), was = both[r.list]; if (!was) { both[r.list] = { ...r }; continue }        // one item can be both had and wanted
      const two = [], safe = x => Math.min(x.qty || 1, x.keep || 1); if (was.keep || r.keep) was.keep = safe(was) + safe(r)          // as when two saved records become one, see Store
      if (r.priority && (!was.priority || PRI[r.priority] < PRI[was.priority])) was.priority = r.priority
      if (r.most != null) { if (was.most != null && was.most !== r.most) two.push(`Another row said the most you’d pay is ${Math.min(was.most, r.most)}.`); was.most = Math.max(was.most ?? 0, r.most) }
      if (r.acquired) { if (was.acquired && was.acquired !== r.acquired) two.push(`Another copy: got on ${r.acquired}.`); was.acquired ||= r.acquired }
      was.qty = (was.qty || 1) + (r.qty || 1); was.paid = was.paid == null && r.paid == null ? null : (was.paid || 0) + (r.paid || 0); was.value = was.value == null && r.value == null ? null : (was.value || 0) + (r.value || 0); if (was.currency && r.currency && was.currency !== r.currency) throw Error(`Two rows for the same item use different currencies: ${r.text}`); was.currency ||= r.currency; if (r.condition && r.condition !== was.condition) { const c = [was.condition, r.condition].filter(Boolean).join(', '); if (c.length > 60) two.push(`Another copy: ${r.condition}.`); else was.condition = c }
      was.note = [was.note, r.note, ...two].filter(Boolean).join('\n'); if (was.note.length > 1000 && r.note.length <= 1000) throw Error(`Several rows are the same item, and their notes together are longer than 1,000 characters: ${r.text}. Shorten them, or skip one of the rows.`)
    }
    const only = o => Object.fromEntries(Object.entries(o).filter(([, v]) => v != null && v !== '' && v !== false)), list = p => [...by].map(([item, { owned: h, wanted: r }]) => {
      const c = p.owned[item], w = p.wanted[item]
      return { item, owned: h ? { ...c, ...only({ note: h.note || !r && w?.note, qty: h.qty, keep: h.keep, condition: h.condition, paid: h.paid, value: h.value, currency: h.currency, acquired: h.acquired }) } : plain(c), wanted: r ? { ...w, ...only({ priority: r.priority, most: r.most, currency: r.currency, note: r.note }) } : null }
    })
    const left = imp.recs.filter(x => !x.pick && x.state !== 'have'), before = imp; imp = left.length ? { ...imp, recs: left, f: 'all', show: 100, note: `${many(by.size, 'item')} added. These rows still need a match.` } : null
    try { await marks(list, `Added ${many(by.size, 'item')} from your list.`, custom) } catch (e) { imp = before; throw e }
    if (!left.length) go('mine'); else scrollTo(0, 0)
  }

  // ---- profiles -----------------------------------------------------------------------------------------
  function who(edit, told = '') {
    const p = edit === 'new' ? { name: '', colour: COLOURS[profs.length % COLOURS.length] } : profs.find(x => x.id === edit)
    $('dlg').innerHTML = `<div class="dlg whos"><div class="top"><h2>${p ? edit === 'new' ? 'New profile' : 'Edit profile' : 'Who’s collecting?'}</h2><button class="x" data-a="close" aria-label="Close">×</button></div>${p ? `<form id="pform"><label>Name<input name="name" maxlength="60" required value="${esc(p.name)}"></label>${swatches(p.colour)}<p class="err" id="p-err" role="alert"></p><button class="main">Save</button> ${p.id ? '<button type="button" data-a="askremove">Remove profile</button>' : ''}<div id="sure"></div></form>` :
      profs.map(x => `<button class="p" data-a="be" data-id="${esc(x.id)}" aria-pressed="${x.id === P.id}"><span class="av c-${esc(x.colour)}">${esc([...x.name][0].toUpperCase())}</span><span><b>${esc(x.name)}</b><br><small>${many(Object.keys(x.owned).length, 'item')}, ${n(Object.keys(x.wanted).length)} wanted</small></span></button>`).join('') + `<p style="margin-top:12px"><button data-a="who" data-id="new">Add a profile</button> <button data-a="who" data-id="${esc(P.id)}">Edit ${esc(P.name)}</button></p>${host.backup ? `<p><a href="${esc(host.backup)}" download>Download a backup</a></p>` : ''}${host.restore ? `<p><label>Bring in a backup<input type="file" id="r-file" accept=".json,application/json"></label><small class="dim">From the website or another computer. Nothing here is replaced: a profile that differs is added beside the one you have.</small></p><p role="status"><b>${esc(told)}</b></p><p class="err" id="r-err" role="alert"></p><p id="r-some" hidden><button type="button">Bring it in without the missing photos</button></p>` : ''}<p class="dim">${live ? esc(host.where ?? 'Profiles are saved on this computer only. They have no password, so anyone using this computer can open them.') : 'This web version is a sample. Changes last until you reload the page.'}</p>`}</div>`
    if (p) $('pform').onsubmit = async e => { e.preventDefault(); const f = e.target.elements; try { const s = take(await call('/api/profile', { id: p.id, name: f.name.value.trim(), colour: f.colour.value })); be(s.id); $('dlg').close() } catch (x) { $('p-err').textContent = x.message } }
    const f = $('r-file'); let last = null; if (f) $('r-some').querySelector('button').onclick = () => bringIn(last, true); if (f) f.onchange = () => bringIn(f.files[0])
    async function bringIn(file, without) {
      if (!file) return; last = file; f.disabled = true; $('r-err').textContent = ''; $('r-some').hidden = true
      try {
        if (file.size > 1e9) throw Error('That file is too large to open here.'); const r = await inTurn(() => host.restore(file, without)), all = r.add.reduce((a, p) => a + p.items, 0); await reload(r.add[0]?.id).catch(() => toast('The backup is saved here, but this page could not show it. Reload the page.'))
        if (document.contains(f)) who(undefined, r.add.length ? `Brought in ${r.add.map(p => p.name).join(', ')}, with ${many(all, 'item')}.${lostNote(r)}` : `Everything in that file is already here.${lostNote(r)}`)
      } catch (e) { if (document.contains(f)) { $('r-err').textContent = e.message; $('r-some').hidden = e.code !== 'missing-photos'; f.disabled = false; f.value = '' } else toast(e.message) }
    }
    if (!$('dlg').open) $('dlg').showModal()
  }
  const lostNote = r => r.lost ? ` ${many(r.lost, 'photo')} could not come along, because the backup file doesn’t hold ${r.lost === 1 ? 'it' : 'them'}.` : ''
  async function reload(id) { if (!live) return; profs = await call('/api/profiles'); be([id, P.id].find(x => profs.some(p => p.id === x)) || profs[0].id) }
  function be(id) { imp = judging = null; chosen.clear(); P = profs.find(x => x.id === id) || profs[0]; remember(); open = null; page = 0; moving = picked = null; draw() }

  // ---- drawing and events ----------------------------------------------------------------------------------
  let view = 'search', shelfAt = 0; const spots = {}        // how far down each page was, so coming back to a long list finds the same place
  const also = {}, kin = i => i.line && !i.own ? items.filter(x => x.line === i.line && (i.dex.length ? x.dex.includes(i.dex[0]) : !x.dex.length)).length : 0      // also: pages another file draws, see guide.js
  function draw() {
    const a = document.activeElement, key = a?.dataset?.a && [a.dataset.a, a.dataset.id, a.dataset.at], inSheet = $('sheet').open
    $('whoBtn').removeAttribute('aria-label'); $('whoBtn').innerHTML = `<span class="vh">Profiles: </span><span aria-hidden="true" class="av c-${esc(P.colour)}">${esc([...P.name][0].toUpperCase())}</span><span>${esc(P.name)}</span>`
    ; ({ search: () => { welcome(); results() }, mine: collection, wish: wishlist, binders, import: importPage, find: photoActs, ...also })[view]?.(); if (inSheet && !$('sheet').contains(document.activeElement?.closest('form'))) sheetDraw()
    if (key && !document.contains(a)) [...(inSheet ? $('sheet') : document).querySelectorAll(`[data-a="${key[0]}"]`)].find(x => x.dataset.id === key[1] && x.dataset.at === key[2])?.focus({ preventScroll: true })
  }
  const A = {
    scope: d => { S.scope = d.id; for (const k of ['kind', 'line', 'set']) $('f-' + k).value = ''; shown = 60; try { localStorage.setItem('scope', d.id) } catch { } results() },
    // Picks from what the search shows, so with no filters it is the whole catalogue.
    random: (d, b) => { const again = !!b.closest('dialog'), i = Core.random(hunt(every()), again ? sheetId : null); if (!i) return toast('That is the only item your search finds.'); sheet(i.id, 0, true); if (again) { $('sheet').scrollTop = 0; $('sheet').querySelector('[data-a=random]').focus({ preventScroll: true }) } },
    several: () => { several = !several; chosen.clear(); results() }, pickall: () => { found.forEach(i => chosen.add(i.id)); results() }, picknone: () => { chosen.clear(); results() }, pickown: () => bulk('owned'), pickwish: () => bulk('wanted'),
    addown: () => editOwn(view === 'search' ? { title: S.q.trim(), dex: S.dex ? [S.dex] : [], kind: S.kind || undefined } : {}), photoown: () => editOwn({ title: $('text').value.trim() }, '', shot()), editown: d => editOwn(P.custom[d.id], d.id), instead: d => { $('dlg').close(); if (!P.owned[d.id]) own(d.id) },
    delown: d => guard(async () => { const t = title(d.id); $('dlg').close(); $('sheet').close(); await marks(() => [{ item: d.id, owned: null, wanted: null }], `Deleted ${t}`, { [d.id]: null }) }), usephoto: d => guard(() => addPhoto(d.id, shot())),
    readlist: () => tell(() => readList(Core.parse($('i-text').value))), restart: () => { imp = judging = null; draw() }, ifilter: d => { imp.f = d.id; imp.show = 100; draw() }, imore: () => { imp.show += 100; draw() }, ownall: () => { imp.recs.forEach(x => { if (x.state === 'none' && !x.pick) x.pick = 'own' }); draw() }, iadd: (d, b) => { b.disabled = true; guard(addRows).finally(() => { b.disabled = false }) },
    ifind: d => pickFrom('Find the match', 'Search the catalogue', every(), imp.recs[d.id].rec.name || imp.recs[d.id].rec.pokemon, 'best', 'ipick', d.id, ''), ipick: d => { const x = imp.recs[d.at]; x.pick = d.id; if (!x.options.some(o => o.id === d.id)) x.extra = get(d.id); $('dlg').close(); draw() },
    own: d => own(d.id), got: d => got(d.id), drop: d => { $('dlg').close(); drop(d.id) }, wish: d => wish(d.id), item: d => sheet(d.id), more: () => { shown += 60; results() }, morewish: () => { V.wants = (V.wants || 60) + 60; wishOut() }, moremine: () => { V.show = (V.show || 120) + 120; mineOut() }, desc: () => { S.desc = !S.desc; results() }, seehits: () => { $('filters').open = false; $('filters').scrollIntoView({ block: 'start' }); $('filters').firstElementChild.focus({ preventScroll: true }) }, reset: () => reset(), go: d => go(d.id),
    only: d => { const q = $('f-q'); q.value = q.value.trim().split(/\s+/).slice(0, -1).join(' '); $('f-poke').value = names[d.id - 1]; shown = 60; results(); q.focus() }, unpoke: () => { $('f-poke').value = ''; results() }, poke: d => { $('sheet').close(); go('search'); reset({ poke: names[d.id - 1] }) },
    mtab: d => { V.mine.stats = !!d.id; draw() }, export: d => exportBox(d.id), trade: () => tradeBox(), paperclose: paperClose, printnow: () => guard(async () => { if (!live && window.claude?.use) throw Error('This sample page can’t print. The app can.'); await Promise.all([...papers.querySelectorAll('img')].map(i => i.decode().catch(() => { }))); print() }),
    design: () => editLook(cur()), plainlook: () => editLook({ ...editLook.draft, look: {} }), pickfront: () => { const b = editLook.draft; pickFrom('Choose the cover item', 'Search this binder', lay(b).filter(i => i?.id && !i.ghost), '', '', 'front', 0, 'This binder has none of your items yet.') }, front: d => { const b = editLook.draft; editLook({ ...b, look: { ...b.look, front: d.id } }) },
    kind: d => { V[d.v].kind = d.id; draw() }, flip: d => { V[d.v].desc = !V[d.v].desc; draw() }, allsets: () => { V.all = true; draw() }, missing: d => { go('search'); reset({ set: d.id, mine: 'missing', sort: 'number' }) },
    close: (d, b) => b.closest('dialog').close(), hush: quiet, undo: () => { quiet(); const f = undo; undo = null; if (f) guard(f) }, photoback: () => guard(() => photoBack(P.id, sheetId)), nophoto: () => { const profile = P.id, item = sheetId; guard(() => inTurn(async () => { take(await call('/api/photo', { profile, item, images: [] })); if (sheetId === item) sheetDraw(); draw() })) },
    who: d => who(d.id), be: d => { be(d.id); $('dlg').close() }, askremove: () => { const x = profs.find(p => p.id === P.id); $('sure').innerHTML = `<p style="margin-top:14px">Remove ${esc(x.name)}, with ${many(Object.keys(x.owned).length, 'item')}, ${n(Object.keys(x.wanted).length)} wanted and ${many(x.binders.length, 'binder')}?${live ? esc(host.removed == null ? ' The file is kept in private/profiles/removed.' : host.removed && ' ' + host.removed) : ''}</p><button type="button" data-a="remove">Yes, remove it</button>` },
    remove: () => guard(async () => { profs = await call('/api/profile/remove', { id: P.id }); be(profs[0].id); $('dlg').close() }),
    wpick: (d, b) => { const on = !W.picks.has(d.id); W.picks[on ? 'add' : 'delete'](d.id); b.setAttribute('aria-pressed', on) }, wgo: () => guard(setUp), wskip: () => { welcomed(); welcome(); $('f-q').focus() },
    newbinder: () => editBinder({ ...blank }), editbinder: () => editBinder(cur()), preset: d => editBinder({ ...blank, ...PRESETS()[d.id][1][d.at] }), copybinder: () => { const { id, ...b } = cur(); editBinder({ ...b, name: (b.name + ' copy').slice(0, 60) }) }, open: d => { shelfAt = scrollY; open = d.id; page = 0; draw(); scrollTo(0, 0) }, shelf: () => { open = null; moving = picked = null; draw(); scrollTo(0, shelfAt) },
    turn: d => { page += +d.id; draw() }, bdesc: () => put(b => ({ ...b, desc: !b.desc })), move: () => { moving = moving === null ? 1 : null; picked = null; draw() }, fill: () => choose(-1),
    delbinder: () => { const b = cur(), pid = P.id; $('dlg').close(); open = null; guard(async () => { take(await call('/api/binder/remove', { profile: pid, id: b.id })); draw(); toast(`Deleted the binder ${b.name}. Your items are still in your collection.`, async () => { take(await call('/api/binder', { profile: pid, binder: b })); draw() }) }) },
    place: async d => { const at = +d.at; await put(b => { const s = b.sort === 'hand' ? ids(lay(b)) : [...b.slots]; if (b.slots.includes(d.id)) return; if (at >= 0) { while (s.length <= at) s.push(null); s[at] = d.id } else s.push(d.id); return { ...b, slots: s } }); at >= 0 ? $('dlg').close() : choose(-1, $('pickq').value) },
    placeall: async () => { const b = cur(), add = found.pick.map(i => i.id); $('dlg').close(); await put(b => { const s = b.sort === 'hand' ? ids(lay(b)) : b.slots, there = new Set(s); return { ...b, slots: [...s, ...add.filter(i => !there.has(i))] } }, `Added ${many(add.length, 'item')} to ${b.name}.`) },
    other: d => { const b = cur(), s = +d.id; $('sheet').close(); pickFrom(`Choose a ${names[s - 1]}`, 'Search your collection', fits(b, s), '', 'added', 'pickdex', s, '') }, pickdex: d => { const b = cur(); $('dlg').close(); put(b => ({ ...b, picks: { ...b.picks, [d.at]: d.id } }), `${title(d.id)} now shows in ${b.name}.`) },
    share: d => guard(async () => { const t = await host.share(d.id); if (t) toast(t) }),
    dups: () => { V.mine.spare = !V.mine.spare; draw() },
    pocket: d => { const at = +d.at; if (moving !== null) { if (picked === null) { if (d.id) { picked = at; draw() } } else swap(picked, at) } else if (d.slot && !d.id) { go('search'); reset({ poke: names[d.slot - 1] }) } else d.id ? sheet(d.id, +d.slot) : choose(at) }
  }
  addEventListener('scroll', () => { if (!papers) spots[view] = scrollY }, { passive: true })
  document.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.isComposing && e.target.type === 'search' && matchMedia('(pointer:coarse)').matches) e.target.blur() })        // puts the phone's keyboard away
  document.addEventListener('click', e => { const b = e.target.closest('[data-a]'); if (b) A[b.dataset.a](b.dataset, b); else if (e.target.closest('[data-want]')) $('sheet').close(); else if (e.target.tagName === 'DIALOG') e.target.close() })
  for (const d of ['sheet', 'dlg']) $(d).addEventListener('close', () => { if (up && $(d).contains(T)) { (document.querySelector('dialog[open]') || document.body).append(T); T.showPopover() } })      // keep the way back after the dialog it appeared in
  let behind = false        // the page under an open dialog still lacks the entries that arrived meanwhile
  for (const d of ['sheet', 'dlg']) $(d).addEventListener('close', () => { if (behind && !document.querySelector('dialog[open]')) { behind = false; draw() } })
  $('sheet').addEventListener('close', () => host.sheet?.(null))
  const tell = async f => { if ($('i-err')) $('i-err').textContent = ''; try { await f() } catch (e) { $('i-err') ? $('i-err').textContent = e.message : toast(e.message) } }
  // While someone is choosing an order, the slow part of sorting everything is done behind the open menu, a piece at a time.
  $('search').addEventListener('focusin', e => { if (e.target.id === 'f-sort') ['set', 'number', 'name'].forEach((k, i) => setTimeout(() => Core.ready(every(), k), 60 + i * 60)) })
  $('search').addEventListener('change', e => { const id = e.target.dataset.pick; if (id) { e.target.checked ? chosen.add(id) : chosen.delete(id); picks() } })
  $('import').addEventListener('change', e => { const t = e.target; if (t.id === 'i-file' && t.files[0]) tell(() => readFile(t.files[0])).finally(() => { t.value = '' })        // so the same file can be chosen again once it is mended
    ; if (t.dataset.row) { imp.recs[t.dataset.row].pick = t.value; const y = scrollY; draw(); scrollTo(0, y); $('import').querySelector(`[data-row="${t.dataset.row}"]`)?.focus({ preventScroll: true }) } if (t.dataset.col) { imp.map = imp.map.map((m, i) => i === +t.dataset.col ? t.value : t.value && m === t.value ? '' : m); const m = { ...imp }; tell(async () => { if (await judge(m)) { imp = m; draw() } }) } })
  $('sheet').addEventListener('input', e => { const f = e.target.closest('form'); if (f) jot(f) }); $('sheet').addEventListener('change', sheetSave); $('sheet').addEventListener('submit', e => e.preventDefault())
  for (const v of ['mine', 'wish']) $(v).addEventListener('input', e => { if (e.target.id === v + '-q') { V[v].q = e.target.value; v === 'mine' ? mineOut() : wishOut() } if (e.target.id === v + '-sort') { V[v].sort = e.target.value; V[v].desc = e.target.value === 'added'; draw() } })
  $('binders').addEventListener('change', e => { if (e.target.id !== 'b-sort') return; const to = e.target.value; moving = picked = null; page = 0; put(b => ({ ...b, sort: to, desc: false, slots: to === 'hand' ? ids(lay(b)) : b.slots })) })
  let from = null; const bd = $('binders'), pk = e => e.target.closest?.('.pocket')
  bd.addEventListener('dragstart', e => { const p = pk(e); if (p?.draggable) { from = +p.dataset.at; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', p.dataset.id) } }); bd.addEventListener('dragend', () => { from = null })
  bd.addEventListener('dragover', e => { const p = from !== null && e.target.closest('.pocket'); bd.querySelectorAll('.over').forEach(x => x.classList.remove('over')); if (p) { e.preventDefault(); p.classList.add('over') } }); bd.addEventListener('drop', e => { const p = from !== null && pk(e); if (p) { e.preventDefault(); const a = from; from = null; swap(a, +p.dataset.at) } })
  // Firefox can't drag a button, so pockets that move are divs and need their own key handling.
  bd.addEventListener('keydown', e => { if (e.target.matches('div.pocket') && ['Enter', ' '].includes(e.key)) { e.preventDefault(); e.target.click() } })
  document.addEventListener('keydown', e => { if (papers && e.key === 'Escape') paperClose(); if (view === 'binders' && open && !document.querySelector('dialog[open]') && !/INPUT|SELECT|TEXTAREA/.test(e.target.tagName) && ['ArrowLeft', 'ArrowRight'].includes(e.key)) { const b = $('binders').querySelector(`.turn button:${e.key === 'ArrowLeft' ? 'first' : 'last'}-child`); if (!b.disabled) b.click() } })
  // Another window may have changed the same collection, so it is read again when this one is looked at.
  const sync = () => inTurn(async () => {
    const now = await call('/api/profiles'); if (JSON.stringify(now) === JSON.stringify(profs)) return; const id = P.id; profs = now; P = now.find(p => p.id === id)
    if (!P) { if ($('sheet').open) $('sheet').close(); if ($('dlg').open) $('dlg').close(); return be(now[0].id) } if (!$('dlg').open) draw()
  }).catch(() => { })
  if (live) { document.addEventListener('visibilitychange', () => { if (!P) return; if (document.hidden) leaving(); else sync() }); addEventListener('pagehide', () => P && leaving()) }
  wide.addEventListener('change', () => view === 'binders' && draw())

  return {
    async start(c) {
      sets = c.sets; C = c; names = c.names; kinds = c.kinds; items = await steps(c, 0); byId = new Map(items.map(i => [i.id, i])); for (const id of c.private) byId.get(id).ref = true
      for (const [id, info] of Object.entries(c.display || {})) if (byId.has(id)) byId.get(id).display = info
      if ((c.private.length || c.display) && !F.includes('pictures')) F.push('pictures')
      profs = live ? await api('/api/profiles') : structuredClone(demo.profiles)
      let last; try { last = localStorage.getItem('profile') } catch { } P = profs.find(p => p.id === last) || profs[0]; if (live && await recover()) toast('What you were typing when the page closed is saved.'); try { S.scope = ['tcg', 'non'].find(x => x === localStorage.getItem('scope')) || '' } catch { } searchPage(); return items
    },
    show(v) { paperClose(); const moved = v !== view; if (moved && open) spots.binders = shelfAt; view = v; if (v !== 'binders') { open = null; moving = picked = null } draw(); if (moved) scrollTo(0, spots[v] || 0) },
    sync, also: (v, f) => { also[v] = f }, items: () => items, all: every, entry: get, names: () => names, names_ja: () => C.names_ja, shot: f => { pic = f }, describe: (d, photo) => editOwn(d, '', photo), pokemon, has, tile, meta, acts, filter: reset,
    find: q => Core.search(items, { q }), photo: photoActs, me: () => P, redraw: () => { if ($('sheet').open) sheetDraw() }, open: id => { const to = C.merged?.[id], kept = P.owned[id] || P.wanted[id]; if (to && !kept) id = to; if (get(id) || to && kept) sheet(id) },
    // More of the catalogue, loaded after the page opened. c is what start() got, with the new entries at the end of items and sets.
    async add(c) {
      const more = await steps(c, items.length)
      sets = c.sets; C = c; items = items.concat(more); for (const i of more) { byId.set(i.id, i); if (c.display?.[i.id]) i.display = c.display[i.id] } match = lines.all = PRESETS.all = null
      const typing = /INPUT|SELECT|TEXTAREA/.test(document.activeElement?.tagName); if (view === 'search') results(); else if (document.querySelector('dialog[open]')) { behind = true; if ($('sheet').open && !typing && more.some(i => i.id === sheetId)) sheetDraw() } else if (view === 'import' && !imp) { /* left as it is: a file may be being picked, or a list just pasted */ } else if (!typing) draw(); else if ($(view + '-out')) view === 'mine' ? mineOut() : wishOut()
    },
    review: (profile, id, make) => inTurn(async () => take(await call('/api/review', { ...make(profs.find(x => x.id === profile)?.reviews?.[id]), profile, id, was: profs.find(x => x.id === profile)?.reviews?.[id] }))), save, toast,
    reload
  }
}
