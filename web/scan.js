// The Scan page: a photo from the camera or the gallery, the words printed on it, and the entries that fit them. The person picks the right one.
// The photo is read on this device by reader.js. clues.js ranks the entries. Nothing is called a match here: the words can't prove a version.
// looks: only the app on a computer has it. It compares the photo with the owner's private pictures there, and only adds suggestions.
const Scan = ({ $, esc, lib, go, check, looks }) => {
  const box = $('scan'), n = x => x.toLocaleString('en-US'), touch = matchMedia('(pointer:coarse)').matches, cam = !touch && !!navigator.mediaDevices?.getUserMedia, TYPED = ' autocorrect="off" autocapitalize="none" spellcheck="false" autocomplete="off"'
  let photo = null, clues = null, typed = { poke: '', number: '', brand: '' }, kind = '', shown = 12, keep = true, job = 0, film = null, worker = null, ranked = {}, alike = [], seeing = ''

  // ---- reading -------------------------------------------------------------------------------------------
  const waits = new Map
  function ask(img, tell) {
    if (!worker) { worker = new Worker('reader.js'); worker.onmessage = ({ data: d }) => { const w = waits.get(d.id); if (!w) return; if (d.stage) return w.tell(d.stage); waits.delete(d.id); d.error ? w.no(Error(d.error)) : w.yes(d) }; worker.onerror = e => { e.preventDefault?.(); for (const w of waits.values()) w.no(Error(e.message || 'The reader could not start')); waits.clear(); worker = null } }
    return new Promise((yes, no) => { const id = ++ask.last; waits.set(id, { yes, no, tell }); worker.postMessage({ id, img }, [img]) })
  }
  ask.last = 0
  const drawn = (img, side, turn = 0) => { const f = Math.min(1, side / Math.max(img.width, img.height)), w = Math.round(img.width * f), h = Math.round(img.height * f), c = document.createElement('canvas'), g = c.getContext('2d'); [c.width, c.height] = turn % 2 ? [h, w] : [w, h]; g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.translate(c.width / 2, c.height / 2); g.rotate(turn * Math.PI / 2); g.drawImage(img, -w / 2, -h / 2, w, h); return c }
  const found = c => c.poke.size || [...c.numbers.values()].some(v => v > 1)
  // The pictures of thousands of items are read once, in the background, which the page waits for while the print is already shown.
  async function compare(me) {
    const now = () => me === job, pic = photo; alike = []; seeing = ''; if (!looks) return
    const tell = t => { seeing = t; if ($('scan-alike')) $('scan-alike').querySelector('[role=status]').textContent = t }
    try {
      for (let s; now();) { s = await looks(); if (!now() || !s.of) return tell(''); if (s.ready) break; tell(`Learning what your pictures look like, ${n(s.done)} of ${n(s.of)}. This happens once. The suggestions from the print are below.`); await new Promise(r => setTimeout(r, 1500)) }
      if (!now()) return; tell('Comparing the photo with your pictures…'); const hits = await looks(pic); if (!now()) return; alike = hits; seeing = ''
    } catch (e) { console.error(e); if (now()) tell('The photo could not be compared with your pictures.'); return }
    if (guess()) page(); else if (clues) list()      // drawn again only when nothing was typed, so the field in use is kept
  }
  // Many stickers have no print at all. The Pokémon on a picture that looks the same then stands in for the name.
  function guess() {
    const dexes = new Set(alike.map(h => lib.entry(h.id)?.dex.join())), d = [...dexes][0]; if (!clues || clues.poke.size || typed.poke || dexes.size !== 1 || !d || d.includes(',')) return
    clues.poke.set(+d, 1); clues.seen = true; typed.poke = clues.first.poke = lib.names()[d - 1]; return true
  }
  async function take(file) {
    const me = ++job, now = () => me === job, say = t => { if (now() && $('scan-say')) $('scan-say').textContent = t }; stop(); clues = null; photo = null; typed = { poke: '', number: '', brand: '' }; kind = ''; shown = 12
    let img; try { img = await createImageBitmap(file) } catch { if (now()) page('That photo could not be opened. Save it as JPEG or PNG and try again.'); return }
    if (!now()) return img.close(); photo = drawn(img, 1600).toDataURL('image/jpeg', .88)      // drawing it again drops the place and camera details
    compare(me); page(); say('Getting the reader ready. The first time, this downloads about 20 MB.')
    try {
      // A card held upside down or sideways gives no names, so the photo is turned and read again until something is recognised.
      let best = null; for (const turn of [0, 2, 1, 3]) {
        const r = await ask(await createImageBitmap(drawn(img, 2600, turn)), () => say(turn ? 'Nothing recognised yet. Turning the photo and trying again…' : 'Reading the photo…')); if (!now()) return
        const c = Clues.read(r.lines, lib.names(), lib.names_ja()); if (!best || found(c)) best = c; if (found(c)) break
      }
      clues = best
    } catch (e) { console.error(e); if (now()) { clues = Clues.read([], lib.names(), lib.names_ja()); page('The photo could not be read on this device. Type what is on the item instead.') } return } finally { img.close() }
    const top = [...clues.poke].sort((a, b) => b[1] - a[1])[0], no = [...clues.numbers].sort((a, b) => b[1] - a[1])[0]; typed = { poke: top ? lib.names()[top[0] - 1] : '', number: no?.[1] > 1 ? no[0] : '', brand: '' }; clues.first = { ...typed }; guess(); page()
  }

  // ---- camera of a computer ----------------------------------------------------------------------------------
  const stop = () => { film?.getTracks().forEach(t => t.stop()); film = null; if ($('scan-film')) $('scan-film').hidden = true }
  async function roll() {
    stop(); const me = ++job; if (photo && !clues) { photo = null; page() }      // a photo still being read is given up
    let s; try { s = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment', width: { ideal: 1920 }, height: { ideal: 1080 } } }) } catch (e) { return page(e.name === 'NotFoundError' ? 'No camera was found. Choose a photo instead.' : 'The camera could not be used. Allow it in the browser, or choose a photo instead.') }
    if (me !== job || box.hidden) return s.getTracks().forEach(t => t.stop()); film = s; $('scan-film').hidden = false; const v = $('scan-film').querySelector('video'); v.srcObject = s; await v.play().catch(() => { })
  }
  const snap = () => { const v = $('scan-film').querySelector('video'); if (!v.videoWidth) return; const c = document.createElement('canvas'); c.width = v.videoWidth; c.height = v.videoHeight; c.getContext('2d').drawImage(v, 0, 0); c.toBlob(b => b && take(b), 'image/jpeg', .95) }
  new MutationObserver(() => box.hidden && stop()).observe(box, { attributes: true, attributeFilter: ['hidden'] })

  // ---- the page --------------------------------------------------------------------------------------------------
  function page(err = '') {
    const icon = Shell.icon('scan'), again = photo ? 'Take another' : 'Take a photo'
    box.innerHTML = `<h2>Scan an item</h2><p class="dim scan-what">Photograph the side with the name or number. Oddbinder reads the print and suggests items, and you pick the right one.${looks ? ' It also compares the photo with the private pictures on this computer.' : ''} The photo is read on this device and isn’t sent anywhere.</p>
    <div class="scan-go">${touch ? `<label class="btn main">${icon}<span>${again}</span><input type="file" accept="image/*" capture="environment" data-s="file"></label>` : cam ? `<button class="main" data-s="roll">${icon}<span>${photo ? 'Use the camera again' : 'Use the camera'}</span></button>` : ''}<label class="btn${touch || cam ? '' : ' main'}"><span>Choose a photo</span><input type="file" accept="image/*" data-s="file"></label></div>
    <div id="scan-film" hidden><video playsinline muted></video><div class="scan-go"><button class="main" data-s="snap">Take the photo</button><button data-s="stop">Cancel</button></div></div><p class="err" role="alert">${esc(err)}</p>
    ${!photo ? '' : `<div class="two scan-two"><div><img class="scan-pic" src="${photo}" alt="Your photo">${clues ? `<label class="check"><input type="checkbox" data-s="keep"${keep ? ' checked' : ''}>Save this photo with an item I add to my collection</label>` : ''}</div>
    <div>${!clues ? '<p id="scan-say" role="status"></p>' : `<h3>${clues.seen ? 'No name was read' : clues.first?.poke || clues.first?.number ? 'What the photo says' : 'Nothing recognised on the photo'}</h3><p class="dim">${clues.seen ? 'The Pokémon below comes from a picture that looks the same. Correct it if it’s wrong.' : clues.first?.poke || clues.first?.number ? 'Correct anything that was misread.' : 'Type the Pokémon or the number. Many stickers and toys have no print to read.'}</p>
    <div class="scan-form"><label>Pokémon<input data-t="poke"${TYPED} list="dexlist" value="${esc(typed.poke)}"></label><label>Number<input data-t="number"${TYPED} value="${esc(typed.number)}"></label><label>Brand, set or other words<input data-t="brand"${TYPED} value="${esc(typed.brand)}" placeholder="e.g. Topsun"></label></div><div id="scan-alike" aria-live="polite"></div><div id="scan-out" aria-live="polite"></div>`}</div></div>`}`
    if (clues) list()
  }
  // What was typed replaces what was read. Left as it was read, the other readings of the photo still count.
  function asked() {
    const c = { ...clues, poke: clues.poke, numbers: clues.numbers }, was = clues.first || { poke: '', number: '' }, d = typed.poke && lib.pokemon(typed.poke)
    if (typed.poke !== was.poke) c.poke = new Map(d ? [[d, 1]] : []); if (typed.number !== was.number) c.numbers = new Map(typed.number.trim() ? [[typed.number.trim(), typed.number.includes('/') ? 3 : 2]] : [])
    return { c, only: typed.poke !== was.poke ? d : null, bad: !!typed.poke.trim() && !d }
  }
  function list() {
    const out = $('scan-out'); if (!out) return
    const { c, only, bad } = asked(), key = JSON.stringify(typed), all = lib.all(); if (ranked.of !== all || ranked.key !== key || ranked.clues !== clues) { const pool = all.filter(i => !only || i.dex.includes(only)); ranked = { of: all, key, clues, hits: Clues.rank(typed.brand.trim() ? Core.search(pool, { q: typed.brand }) : pool, c, 3000) } }
    const same = alike.map(h => lib.entry(h.id)).filter(Boolean), seen = new Set(same.map(i => i.id)), row = (i, why) => `<div class="hit">${lib.tile(i, { mini: 1 })}<div><h3><button data-a="item" data-id="${esc(i.id)}">${esc(i.title)}</button></h3><p>${lib.meta(i)}</p>${why ? `<p>${esc(why)}</p>` : ''}</div>${lib.acts(i.id)}</div>`
    $('scan-alike').innerHTML = `<p role="status" class="dim">${esc(seeing)}</p>${same.length ? `<div class="sec"><p><b>Looks like ${same.length === 1 ? 'this item' : 'these items'}.</b> The drawing fits your photo. The same drawing is often used on several versions and products, so check the details.</p>${same.slice(0, 12).map(i => row(i, '')).join('')}</div>` : ''}`
    const best = ranked.hits[0]?.score || 0, near = ranked.hits.filter(h => h.score > best - 2.2 && !seen.has(h.item.id)), by = i => i.line || i.kind, m = new Map; for (const h of near) m.set(by(h.item), (m.get(by(h.item)) || 0) + 1); if (kind && !m.has(kind)) kind = ''
    const hits = kind ? near.filter(h => by(h.item) === kind) : near, kinds = [...m].sort((a, b) => b[1] - a[1]).slice(0, 10)
    out.innerHTML = `${bad ? `<p class="err">No Pokémon called “${esc(typed.poke)}”.</p>` : ''}${hits.length ? `<p><b>${n(hits.length)} ${hits.length === 1 ? 'item fits' : 'items could fit'}</b>, best first. ${clues.seen ? 'These are of the same Pokémon.' : 'These are suggestions from the print.'} Check the details, such as back colour, stamp and foil, before you add one.</p>${kinds.length > 1 ? `<div class="chips" role="group" aria-label="Narrow by brand or type">${kinds.map(([k, c]) => `<button data-s="kind" data-id="${esc(k)}" aria-pressed="${k === kind}">${esc(k)} ${n(c)}</button>`).join('')}</div>` : ''}
      ${hits.slice(0, shown).map(({ item: i, same }) => row(i, same.length ? `Same ${same.join(', ')}` : '')).join('')}${hits.length > shown ? `<p><button data-s="more">Show ${n(Math.min(24, hits.length - shown))} more</button></p>` : ''}` : bad || same.length ? '' : '<p>No item in the catalogue fits that.</p>'}
      <div class="sec"><p>Not here?</p><div class="chips"><button data-s="search">Search the catalogue</button><button data-s="own">Add it as my own item</button>${check ? '<button data-s="check">Compare it with reference pictures</button>' : ''}</div></div>`
  }

  let wait
  box.addEventListener('input', e => { const k = e.target.dataset.t; if (!k) return; typed[k] = e.target.value; clearTimeout(wait); wait = setTimeout(() => { shown = 12; list() }, 200) })
  box.addEventListener('change', e => { const t = e.target; if (t.dataset.s === 'keep') keep = t.checked; if (t.dataset.s === 'file' && t.files[0]) { const f = t.files[0]; t.value = ''; take(f) } })
  box.addEventListener('click', e => {
    const d = e.target.closest('button[data-s]')?.dataset; if (!d) return
    ({ roll, snap, stop: () => { job++; stop() }, kind: () => { kind = kind === d.id ? '' : d.id; shown = 12; list() }, more: () => { shown += 24; list() }, check: () => check(photo),
      search: () => { const p = typed.poke && lib.pokemon(typed.poke); go('search'); lib.filter({ q: typed.brand.trim(), ...(p ? { poke: lib.names()[p - 1] } : {}), ...(typed.number.trim() ? { number: typed.number.trim() } : {}) }) },
      own: () => { const p = typed.poke && lib.pokemon(typed.poke); lib.describe({ dex: p ? [p] : [], number: typed.number.trim() }, keep ? photo : null) } })[d.s]()
  })
  // The library draws this page again after every change to the collection, and when the official cards arrive. Fields being typed in are left alone.
  lib.also('scan', () => { if (!box.firstChild) page(); else if (clues) list() }); lib.shot(() => keep && clues ? photo : null)
}
