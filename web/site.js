// Starts the website: loads the catalogue files, opens the collection saved on this device, and adds the backup and credits pages.
(async () => {
  const $ = i => document.getElementById(i), esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';'), n = x => x.toLocaleString('en-US')
  const VIEWS = ['search', 'scan', 'sets', 'guide', 'mine', 'wish', 'binders', 'import', 'unsure', 'backup', 'credits'], get = async f => { const r = await fetch(f); if (!r.ok) throw Error(`${f}: ${r.status}`); return r.json() }
  const STATUS = { reported: 'collector report', documented: 'published reference' }
  const srcLink = (u, t) => u === 'owner' ? 'read from a real item' : `<a href="${esc(u)}" target="_blank" rel="noopener">${t}</a>`
  let info, where, store, lib, guide, ready = false, shown = null
  const factsHtml = it => it.away ? '<p class="dim">Connect to the internet to see where this item’s facts came from.</p>' : `<details><summary>Catalogue facts and sources</summary><dl>${Object.entries(it.facts).map(([k, f]) => `<dt>${esc(k.replace(/_/g, ' '))}</dt><dd>${esc(f.value)} <small>(${srcLink(f.source, STATUS[f.status])}${f.also.map(u => ', ' + srcLink(u, u === 'owner' ? '' : 'also ' + esc(new URL(u).hostname.replace(/^www\./, '')))).join('')})</small></dd>`).join('')}</dl><p class="dim">${esc(it.notes)}</p></details>`
  async function api(path, b) {
    if (path === '/api/item') return get(`data/facts-${where.get(b.id)}.json`).then(f => Catalogue.item(f, b.id), () => ({ away: true }))
    if (path === '/api/sheet') return Xlsx.read(await (await fetch(b.file)).arrayBuffer())
    return store.call(path, b)
  }

  // ---- addresses: #page, and ?item=id for one item ---------------------------------------------------
  const itemNow = () => new URLSearchParams(location.search).get('item'), url = (item, page) => location.pathname + (item ? '?item=' + encodeURIComponent(item) : '') + (page ? '#' + page : ''), here = () => location.hash.slice(1)
  function tab(to) {
    const [t, ...rest] = to.split('/'), at = t === 'import' ? 'mine' : t; for (const v of VIEWS) { $(v).hidden = v !== t; const b = $('t-' + v); if (b) v === at ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current') }
    $('t-' + at)?.scrollIntoView({ block: 'nearest', inline: 'nearest' }); if (here() !== to) history[here() ? 'pushState' : 'replaceState'](null, '', url(itemNow(), to))
    if (t === 'backup') backupPage(); if (t === 'credits') credits(); guide.at(t, rest.join('/')); lib.show(t)
  }
  let waiting = false, loaded = null
  async function more(m, titles) {
    const l = $('loading'); l.textContent = 'Loading the official card list…'; l.hidden = false
    try { const at = m.catalog.items.length; Catalogue.merge(await part(true), info, m); for (const i of m.catalog.items.slice(at)) titles.set(i[0], i[1]); await lib.add(m.catalog); waiting = false; l.remove(); if (itemNow() !== shown) route() }
    catch (e) { console.error(e); waiting = false; l.innerHTML = 'The official card list didn’t load. <button>Try again</button>'; l.querySelector('button').onclick = () => { waiting = true; loaded = more(m, titles) }; if (itemNow() !== shown) route() }
  }
  function route() {
    if (!ready) return; tab(VIEWS.includes(here().split('/')[0]) ? here() : 'search'); const id = itemNow()
    if (!id) { if ($('sheet').open) $('sheet').close() } else if (id !== shown || !$('sheet').open) { lib.open(id); if (shown === itemNow()) return; if (waiting && !where.has(id)) return; if ($('sheet').open) $('sheet').close(); history.replaceState(null, '', url(null, here())); say('That item is not in the catalogue.') }
  }
  const sheet = id => { if (!id && $('sheet').open) return; shown = id; if (id === itemNow()) return; if (id) history[itemNow() ? 'replaceState' : 'pushState'](null, '', url(id, here())); else history.replaceState(null, '', url(null, here())) }
  async function share(id) {
    const u = location.origin + url(id, ''), t = document.title; try { if (navigator.share && matchMedia('(pointer:coarse)').matches) return await navigator.share({ title: t, url: u }); await navigator.clipboard.writeText(u); return 'Link copied' } catch (e) { return e.name === 'AbortError' ? '' : u }
  }

  // ---- messages above the page --------------------------------------------------------------------------
  const say = (text, label, act) => { $('note').hidden = !text; $('note').innerHTML = `<span>${esc(text)}</span>${label ? `<button>${esc(label)}</button>` : ''}`; if (label) $('note').querySelector('button').onclick = act }
  let hushed = false
  const nudge = s => { if (!hushed && s.unsaved >= 25) { hushed = true; say(`${n(s.unsaved)} changes ${s.at ? 'since your last backup' : 'and no backup yet'}. Your collection is only on this device.`, 'Back up now', () => { say(''); tab('backup') }) } if (!$('backup').hidden) backupPage() }

  // ---- backup --------------------------------------------------------------------------------------------
  let told = ''
  // An app on the home screen of a phone can't download, so it opens the share sheet, which has "Save to Files".
  async function save(file) {
    if (matchMedia('(display-mode:standalone)').matches && matchMedia('(pointer:coarse)').matches && navigator.canShare?.({ files: [file] })) return navigator.share({ files: [file] }).catch(e => { if (e.name === 'AbortError') throw e; throw Error('This phone would not save the file. Try again.') })
    const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(file), download: file.name }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 60000)
  }
  async function backupPage() {
    const s = await store.status(), kept = await navigator.storage?.persisted?.().catch(() => false)
    $('backup').innerHTML = `<div><h2>Backup</h2><p>Your collection, wishlist, binders and photos are saved in this browser on this device, and nowhere else. ${kept ? 'The browser has agreed to keep them, but clearing its data still deletes them.' : 'Clearing the browser’s data deletes them, and some browsers clear sites you haven’t opened for a while.'}</p><p role="status"><b>${esc(told)}</b></p>
    <div class="sec"><h3>Save a backup</h3><p>${s.at ? `Last backup: ${esc(s.at)}. ${s.unsaved ? `${n(s.unsaved)} ${s.unsaved === 1 ? 'change' : 'changes'} since then.` : 'Nothing has changed since then.'}` : 'You haven’t made a backup on this device yet.'} The file holds every profile and photo, so keep it somewhere private.</p><button class="main" id="b-save">Save a backup file</button></div>
    <div class="sec"><h3>Bring in a backup</h3><p>Use this to move to a new phone or computer, or to bring in a collection from the PC app. Nothing here is replaced: a profile that differs is added beside the one you have.</p><label>Backup file<input type="file" id="b-file" accept=".json,application/json"></label></div><p class="err" id="b-err" role="alert"></p><p id="b-some" hidden><button type="button">Bring it in without the missing photos</button></p></div>`
    const run = async (el, f) => { el.disabled = true; told = ''; $('b-err').textContent = ''; $('b-some').hidden = true; try { await f(); await backupPage() } catch (e) { if (e.name !== 'AbortError') { $('b-err').textContent = e.message; $('b-some').hidden = e.code !== 'missing-photos' } el.disabled = false } }
    $('b-save').onclick = e => run(e.target, async () => {
      const b = await store.backup(); await save(b.file)
      await b.done(); told = `Backup file made. Check that it is where you want it.${b.lost.length ? ` ${n(b.lost.length)} ${b.lost.length === 1 ? 'photo is' : 'photos are'} no longer in this browser, so the file does not hold ${b.lost.length === 1 ? 'it' : 'them'}. The first is the photo of “${b.lost[0].item}”.` : ''}`; say('')
    })
    let last = null; $('b-file').onchange = e => { last = e.target.files[0]; if (last) bringIn(e.target); e.target.value = '' }; $('b-some').querySelector('button').onclick = e => bringIn(e.target, true)
    const bringIn = (el, without) => run(el, async () => {
      const r = await store.restore(last, without), items = r.add.reduce((a, p) => a + Object.keys(p.owned).length, 0); await lib.reload(r.add[0]?.id).catch(() => say('The backup is saved here, but this page could not show it. Reload the page.'))
      told = r.add.length ? `Brought in ${r.add.map(p => p.name).join(', ')}, with ${n(items)} ${items === 1 ? 'item' : 'items'}.` : 'Everything in that file is already here.'; if (r.lost) told += ` ${n(r.lost)} ${r.lost === 1 ? 'photo' : 'photos'} could not come along, because the backup file doesn’t hold ${r.lost === 1 ? 'it' : 'them'}.`
    })
  }

  function credits() {
    $('credits').innerHTML = `<h2>Sources and credits</h2><p>The catalogue holds facts such as names, numbers and years. Each entry links to the page its facts came from, or says that they were read from a real item. ${info.pictures ? `${n(info.pictures)} ${info.pictures === 1 ? 'entry has a picture' : 'entries have a picture'}, shown with permission or under an open licence and credited beside it.` : 'It has no pictures taken from those pages.'}</p>${info.sources.map(s => `<div class="card"><h3>${s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.name)}</a>` : esc(s.name)}</h3><p>${n(s.count)} entries. ${esc(s.note)}${s.licence ? ` <a href="${esc(s.licence)}" target="_blank" rel="noopener license">${esc(s.licence_name)}</a>` : ''}</p><p class="dim">File: <a href="data/${esc(s.key)}.json">${esc(s.key)}.json</a></p></div>`).join('')}<p class="dim" style="margin-top:18px">Catalogue version ${esc(info.version)}, made ${esc(info.made)}.</p>`
  }

  // A tap while the catalogue is still loading is remembered, and route() opens that page once it is ready.
  Shell.listening = true; document.querySelector('nav').addEventListener('click', e => { const b = e.target.closest('button'), t = b?.id.startsWith('t-') && b.id.slice(2); if (t) ready ? tab(t) : history.replaceState(null, '', url(itemNow(), t)) })

  // ---- start ---------------------------------------------------------------------------------------------
  const part = late => Promise.all(info.sources.filter(s => !!s.late === late).map(s => get(`data/${s.key}.json`)))
  try {
    info = await get('data/index.json'); const m = Catalogue.merge(await part(false), info), titles = new Map(m.catalog.items.map(i => [i[0], i[1]])); where = m.where; m.catalog.merged = await get('data/merged.json'); if (info.pictures) m.catalog.display = await get('data/pictures.json'); const late = info.sources.some(s => s.late)
    store = await Store.open({ title: id => titles.get(id), kinds: info.kinds, dexes: info.names.length, moved: m.catalog.merged }, nudge, () => lib?.sync())
    lib = Library({ $, esc, api, live: true, factsHtml, go: tab, shot: () => null, host: { pic: store.pic, all: () => loaded, listings: false, sheet, share, save, where: 'Profiles are saved in this browser on this device only. They have no password, so anyone using this device can open them.', removed: 'This can’t be undone.' } })
    await lib.start(m.catalog); guide = Guide({ $, esc, lib, go: tab, texts: await get('data/guides.json') }); Review({ $, esc, lib, list: await get('data/unsure.json') }); Scan({ $, esc, lib, go: tab }); $('loading').hidden = true; $('whoBtn').hidden = false; ready = true; waiting = late; route();
    if (late) loaded = more(m, titles); addEventListener('popstate', route); nudge(await store.status())
  } catch (e) { console.error(e); $('loading').textContent = ready ? e.message : `The site could not start. ${e.message}`; return }
  if ('serviceWorker' in navigator) {
    const first = !navigator.serviceWorker.controller, r = await navigator.serviceWorker.register('sw.js').catch(() => null); if (!r) return
    const offer = w => w && say('A new version is ready.', 'Reload', () => w.postMessage('now')); let going = false; navigator.serviceWorker.addEventListener('controllerchange', () => { if (!first && !going) { going = true; location.reload() } })
    if (r.waiting && !first) offer(r.waiting); r.addEventListener('updatefound', () => { const w = r.installing; w.addEventListener('statechange', () => { if (w.state === 'installed' && !first) offer(w) }) })
  }
})()
