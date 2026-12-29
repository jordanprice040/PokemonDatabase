// Offering photos to the catalogue, and checking them. This step runs on the PC app only: photos stay on this computer.
// The server repeats every check, and it alone decides whether a photo proves the exact version (finder/contributions.py).
function Contribute({ $, esc, api, go, me, open, redraw }) {
  const box = $('photos'), STATUS = { waiting: 'Waiting for a check', fix: 'Needs a better photo', refused: 'Not accepted', unsettled: 'Version not certain', shown: 'Shown on the item', withdrawn: 'Taken back' }
  let rows = [], form = null, look = null, err = ''
  const many = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`, day = t => new Date(t).toLocaleDateString(), pic = (r, p, k = '-show') => `/contributed/${r.id}/${p.name}${k}.jpg`
  const load = async () => { rows = await api('/api/contributions') }, mine = r => r.by.id === me().id
  const read = f => new Promise((y, n) => { const r = new FileReader; r.onload = () => y(r.result); r.onerror = () => n(Error('That file could not be read.')); r.readAsDataURL(f) })
  const bad = () => `<p class="err" role="alert" id="c-err">${esc(err)}</p>`
  const fail = e => { err = e.message; const x = $('c-err'); if (x) { x.textContent = err; x.scrollIntoView({ block: 'nearest' }) } }
  const worth = v => v === 'none printed' ? 'missing' : v
  const items = ns => `<ul>${ns.map(([l, t]) => `<li class="${{ ok: 'y', warn: 'w', stop: 'n' }[l]}" data-m="${{ ok: '✓', warn: '!', stop: '✕' }[l]}">${esc(t)}</li>`).join('')}</ul>`

  // ---- the list ------------------------------------------------------------------------------------------
  function list() {
    const sec = (h, d, f, act) => { const x = rows.filter(f); return x.length ? `<div class="sec"><h2>${h}</h2><p class="dim">${d}</p>${x.map(r => row(r, act)).join('')}</div>` : '' }
    box.innerHTML = `<h2>Photos for the catalogue</h2><p class="dim" style="max-width:68ch">To add one, open an item and choose “Add a photo to the catalogue”. For now everything stays on this computer. Nothing is sent anywhere, and the photo terms are a draft.</p>${bad()}` + (rows.length ?
      sec('To check', 'Is each one fine to show, and does it prove the exact version?', r => r.status === 'waiting') + sec('Needs a better photo', 'Sent back with a reason.', r => r.status === 'fix') + sec('Version not certain', 'Not shown on any item until something settles which version it is.', r => r.status === 'unsettled') +
      sec('Shown', 'A second person’s check is needed before a photo can be used for matching.', r => r.status === 'shown') + sec('Closed', '', r => ['refused', 'withdrawn'].includes(r.status)) : `<div class="empty"><h3>No photos yet</h3><p>Start with one of your own cards.</p><button class="main" data-c="search">Find an item</button></div>`)
  }
  const row = r => `<div class="offer"><div class="thumbs">${r.photos.map(p => `<img src="${pic(r, p)}" alt="${esc(p.label)}">`).join('') || '<span class="dim">Photos deleted</span>'}</div><div><h3>${esc(r.title)}</h3><p class="dim">${STATUS[r.status]}${r.label ? '. ' + r.label : ''}${r.test ? '. Kept as a test copy' : ''}<br>From ${esc(r.by.name)}${r.orphan ? ' (profile removed)' : ''}, ${day(r.sent)}</p>${r.reason ? `<p>${esc(r.reason)}</p>` : ''}</div>
    <div class="acts">${['waiting', 'unsettled', 'shown'].includes(r.status) ? `<button${r.status === 'waiting' ? ' class="main"' : ''} data-c="check" data-id="${r.id}">${r.status === 'waiting' ? 'Check' : 'Check again'}</button>` : ''}${['fix', 'unsettled'].includes(r.status) && mine(r) ? `<button data-c="again" data-id="${r.id}">Send better photos</button>` : ''}${r.status !== 'withdrawn' && (mine(r) || r.orphan) ? `<button data-c="back" data-id="${r.id}">Take back</button>` : ''}</div></div>`

  // ---- the form: photos, corners, agreement ----------------------------------------------------------------
  async function start(id, old) {
    err = ''; try { form = { plan: await api('/api/contribute/plan', { item: id }), old, step: 1, at: 0, shots: {}, boxes: {}, credit: old?.credit || '', note: old?.note || '' } } catch (e) { return fail(e) }
    look = null; $('sheet').close(); go('photos')
  }
  const taken = () => form.plan.shots.filter(s => form.shots[s.face]), STEPS = ['Add photos', 'Check each photo', 'Agree and save']
  function draw() {
    const p = form.plan
    box.innerHTML = `<button class="quiet" data-c="stop">Cancel</button><p class="dim" style="margin:0">Step ${form.step} of 3</p><h2 tabindex="-1" id="c-head">${STEPS[form.step - 1]}</h2><p><b>${esc(p.title)}</b></p>${bad()}` + [one, two, three][form.step - 1]()
    if (form.step === 2) editor()
  }
  function move(step, at = 0) { err = ''; form.step = step; form.at = at; draw(); scrollTo(0, 0); $('c-head').focus({ preventScroll: true }) }
  function one() {
    const p = form.plan
    return `${p.lookalikes.length ? `<p class="dim" style="max-width:68ch">Easily confused with ${p.lookalikes.map(esc).join('; ')}${p.more ? `; and ${p.more} more` : ''}.</p>` : ''}${p.twins ? `<p class="dim" style="max-width:68ch">The catalogue doesn’t say how ${many(p.twins, 'other entry').replace('entrys', 'entries')} differ${p.twins === 1 ? 's' : ''} from this one, so these photos may stay under “Version not certain”.</p>` : ''}
    <p>Use the original files, with one item on a plain background. All photos must show the same copy.</p><div class="shots">${p.shots.map(s => { const x = form.shots[s.face]; return `<div class="shot"><h3>${esc(s.name)}</h3><p class="dim">${s.needed ? 'Needed' : 'If you can'}${s.why.length ? `. Shows the ${esc(s.why.join(', '))}` : ''}</p>${x ? `<img src="${x.preview}" alt="Your photo: ${esc(s.name)}">${items(x.notes.filter(n => n[0] === 'stop'))}<button data-c="drop" data-id="${s.face}">Remove</button>` : `<label class="pick">${form.busy === s.face ? 'Opening…' : 'Choose a photo'}<input type="file" accept="image/*,.heic,.heif" data-face="${s.face}"${form.busy ? ' disabled' : ''}></label>`}</div>` }).join('')}</div>
    <button class="main" data-c="next"${form.shots.front && !form.busy ? '' : ' disabled'}>Next</button>`
  }
  async function add(face, file) {
    const f = form; f.busy = face; draw()
    try { const src = await read(file), r = await api('/api/contribute/check', { item: f.plan.id, face, images: [src] }); f.shots[face] = { src, covers: [], ...r }; err = '' } catch (e) { err = e.message }
    f.busy = null; if (form === f && f.step === 1) { draw(); box.querySelector(`[data-c=drop][data-id=${face}],[data-face=${face}]`)?.focus() }
  }

  let mode = 'corners'
  function two() {
    const s = taken()[form.at], x = form.shots[s.face]; if (!x.straight) mode = 'cover'
    return `<h3>${esc(s.name)} <small>(photo ${form.at + 1} of ${taken().length})</small></h3><div class="choose" role="group" aria-label="What dragging does">${x.straight ? `<button data-c="mode" data-id="corners" aria-pressed="${mode === 'corners'}">Set the corners</button>` : ''}<button data-c="mode" data-id="cover" aria-pressed="${mode === 'cover'}">Cover something private</button>${x.covers.length ? '<button data-c="uncover">Undo last cover</button>' : ''}</div>
    <p class="dim" style="max-width:68ch">${mode === 'corners' ? `${x.found ? 'The corners were found for you. Check them.' : 'The corners could not be found.'} Drag each dot to a corner of the item, or select a dot and use the arrow keys.` : 'Drag across a face, an address or a certificate number to cover it. It is painted over for good, and the original is not kept.'}</p>
    <div class="edit"><div class="stage${mode === 'cover' ? ' covering' : ''}" id="stage"><img src="${x.preview}" alt="Your photo: ${esc(s.name)}" draggable="false"><svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><polygon/></svg><div id="covers"></div>${x.straight ? ['Top left', 'Top right', 'Bottom right', 'Bottom left'].map((n, i) => `<button class="dot" data-dot="${i}" aria-label="${n} corner"></button>`).join('') : ''}</div>
    <div id="flat">${flat(x)}</div></div><p><button data-c="prev">Back</button> <button class="main" data-c="next">${form.at + 1 < taken().length ? 'Next photo' : 'Looks right'}</button></p>`
  }
  const flat = x => `${x.flat ? `<h3>Straightened</h3><img src="${x.flat}" alt="The item, straightened and cropped">` : ''}${items(x.notes)}`
  function editor() {
    const s = taken()[form.at], x = form.shots[s.face], st = $('stage'), clamp = v => Math.min(1, Math.max(0, v)), at = e => { const r = st.getBoundingClientRect(); return [clamp((e.clientX - r.left) / r.width), clamp((e.clientY - r.top) / r.height)] }
    const place = () => { if (x.corners) { st.querySelector('polygon').setAttribute('points', x.corners.map(c => c.map(v => v * 100).join(',')).join(' ')); st.querySelectorAll('.dot').forEach((d, i) => { d.style.left = x.corners[i][0] * 100 + '%'; d.style.top = x.corners[i][1] * 100 + '%' }) }
      $('covers').innerHTML = x.covers.map(([a, b, c, d]) => `<i style="left:${Math.min(a, c) * 100}%;top:${Math.min(b, d) * 100}%;width:${Math.abs(c - a) * 100}%;height:${Math.abs(d - b) * 100}%"></i>`).join('') }
    let timer; const again = () => { x.stale = true; clearTimeout(timer); timer = setTimeout(() => recheck(x, s.face), 350) }
    st.onpointerdown = e => {
      const dot = e.target.closest('.dot'); if (mode === 'corners' ? !dot : e.button) return; e.preventDefault(); dot?.focus()
      const i = +dot?.dataset.dot, from = at(e), cover = mode === 'cover' && [...from, ...from]; if (cover) x.covers.push(cover)
      const moved = v => { const p = at(v); if (cover) [cover[2], cover[3]] = p; else x.corners[i] = p; place() }
      const end = () => { removeEventListener('pointermove', moved); removeEventListener('pointerup', end); removeEventListener('pointercancel', end); if (cover) { if (Math.abs(cover[2] - cover[0]) < .01 || Math.abs(cover[3] - cover[1]) < .01) x.covers.pop(); draw() } else again() }
      addEventListener('pointermove', moved); addEventListener('pointerup', end); addEventListener('pointercancel', end)
    }
    st.onkeydown = e => { const i = e.target.dataset?.dot, d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key]; if (i === undefined || !d) return; e.preventDefault(); const k = e.shiftKey ? .02 : .002; x.corners[i] = x.corners[i].map((v, j) => clamp(v + d[j] * k)); place(); again() }
    place()
  }
  async function recheck(x, face) {
    const sent = JSON.stringify(x.corners)
    try { const r = await api('/api/contribute/check', { item: form.plan.id, face, corners: x.corners, images: [x.src] }); if (JSON.stringify(x.corners) !== sent) return; Object.assign(x, { flat: r.flat, notes: r.notes, stale: false }); err = '' } catch (e) { if (JSON.stringify(x.corners) !== sent) return; x.flat = null; x.notes = [['stop', e.message]]; x.stale = false }
    if (form?.step === 2 && form.shots[taken()[form.at].face] === x) $('flat').innerHTML = flat(x)
  }

  function three() {
    const p = form.plan, tick = (k, t) => `<label class="check"><input type="checkbox" data-box="${k}"${form.boxes[k] ? ' checked' : ''}>${esc(t)}</label>`
    return `<div class="say">${p.terms.map(([a, b]) => `<p><b>${esc(a)}</b> ${esc(b)}</p>`).join('')}<p class="dim">Draft wording. Today the photos are only saved on this computer.</p></div>${Object.entries(p.boxes).map(([k, t]) => tick(k, t)).join('')}
    <h3 style="margin:18px 0 6px">Optional</h3>${tick('ai', 'My photos may be used to train an AI model')}<div style="max-width:480px"><label>Credit me as<input data-t="credit" maxlength="60" value="${esc(form.credit)}" placeholder="Leave empty to stay anonymous"></label><label>Anything a reviewer should know<textarea data-t="note" rows="2" maxlength="1000">${esc(form.note)}</textarea></label></div>
    <button data-c="prev">Back</button> <button class="main" data-c="send"${Object.keys(p.boxes).every(k => form.boxes[k]) && !form.busy ? '' : ' disabled'}>${form.busy ? 'Saving…' : 'Save for checking'}</button>`
  }
  async function send() {
    const f = form, s = taken(); f.busy = true; draw()
    try {
      await api('/api/contribute', { item: f.plan.id, profile: me().id, version: f.plan.version, boxes: f.boxes, credit: f.credit, note: f.note, replace: f.old?.id, photos: s.map(({ face }) => ({ face, corners: f.shots[face].corners, covers: f.shots[face].covers })), images: s.map(x => f.shots[x.face].src) })
      if (form === f) form = null; await load(); err = ''; show(); scrollTo(0, 0)
    } catch (e) { f.busy = false; err = e.message; draw() }
  }

  // ---- the check ------------------------------------------------------------------------------------------------
  async function check(id) { try { const r = await api('/api/contribution', { id }); look = { r, fine: false, ticks: new Set, big: 0, reason: '', test: r.test }; err = ''; draw2(); scrollTo(0, 0); $('c-head').focus({ preventScroll: true }) } catch (e) { fail(e) } }
  const left = () => { const gone = new Set(look.r.points.filter(p => look.ticks.has(p.field)).flatMap(p => p.rules_out)); return look.r.kin.filter(k => !gone.has(k.id)) }
  function draw2() {
    const { r } = look, p = r.photos[look.big], still = left(), done = r.reviews.some(x => x.who.id === me().id), ok = look.fine && !still.length && !(done && r.status === 'shown')
    box.innerHTML = `<button class="quiet" data-c="list">Back to photos</button><h2 tabindex="-1" id="c-head">Is this ${esc(r.title)}?</h2><p class="dim">From ${esc(r.by.name)}, ${day(r.sent)}${r.note ? `. Their note: “${esc(r.note)}”` : ''}. You are checking as <b>${esc(me().name)}</b>.${r.label ? ` ${r.label}.` : ''}</p>${bad()}
    <div class="judge"><div><a href="${pic(r, p, p.straight ? '-flat' : '')}" target="_blank" rel="noopener" title="Open at full size"><img class="big" src="${pic(r, p, p.straight ? '-flat' : '')}" alt="${esc(p.label)}"></a><div class="thumbs">${r.photos.map((x, i) => `<button data-c="big" data-id="${i}" aria-pressed="${i === look.big}"><img src="${pic(r, x)}" alt=""><span>${esc(x.label)}</span></button>`).join('')}</div>${items(p.notes)}${r.refs.length ? `<h3>Picture on file</h3><div class="thumbs">${r.refs.map(u => `<img src="${esc(u)}" alt="Picture on file">`).join('')}</div>` : ''}</div>
    <div><h3>1. Is it fine to show?</h3><label class="check"><input type="checkbox" id="c-fine"${look.fine ? ' checked' : ''}>No faces, addresses, watermarks or photos of a screen, and flat sides are cropped to the item’s edges</label>
    <h3 style="margin-top:18px">2. Does it prove the exact version?</h3>${r.kin.length ? `<p class="dim">Tick only what you can see in the photos, not what the sender says.</p>${r.points.map(x => `<label class="check"><input type="checkbox" data-tick="${x.field}"${look.ticks.has(x.field) ? ' checked' : ''}${x.can ? '' : ' disabled'}><span>${x.value ? `The ${esc(x.name)} is <b>${esc(worth(x.value))}</b>` : `It matches the ${esc(x.name)}`}${x.others.length ? `<small>, not ${esc(x.others.slice(0, 4).map(worth).join(', '))}${x.others.length > 4 ? ' or another' : ''}</small>` : ''}${x.can ? '' : `<br><small>Needs a photo: ${esc(x.ask.toLowerCase())}</small>`}</span></label>`).join('')}
      <p class="${still.length ? 'probable' : 'exact'}" role="status"><b>${still.length ? `${many(still.length, 'lookalike')} still possible` : 'Every known lookalike is ruled out'}</b></p>${still.length ? `<ul class="kin">${still.slice(0, 6).map(k => `<li data-m="?">${esc(k.title)}${r.twins.includes(k.id) ? '<br><small>The catalogue doesn’t say how it differs</small>' : ''}${k.refs.length ? `<div class="thumbs">${k.refs.map(u => `<img src="${esc(u)}" alt="Picture on file">`).join('')}</div>` : ''}</li>`).join('')}${still.length > 6 ? `<li data-m="">and ${still.length - 6} more</li>` : ''}</ul>` : ''}` : '<p>The catalogue has no lookalike of this item. Check that it is the right item.</p>'}
    <label class="check"><input type="checkbox" id="c-test"${look.test ? ' checked' : ''}>Keep this copy as a test, never as a reference for matching</label>
    <button class="main" data-c="judge" data-id="shown"${ok ? '' : ' disabled'}>Show it on the item</button>${done && r.status === 'shown' ? '<p class="dim">You already checked this one. The second check has to be someone else.</p>' : ''}
    <h3 style="margin-top:22px">Or give a reason</h3><label>Reason<textarea id="c-why" rows="2" maxlength="500">${esc(look.reason)}</textarea></label><div class="row"><button data-c="judge" data-id="unsettled">Not sure which version</button><button data-c="judge" data-id="fix">Ask for a better photo</button><button data-c="judge" data-id="refused">Don’t accept</button></div></div></div>`
  }
  async function judge(action) { const { r } = look; try { await api('/api/contribution/review', { id: r.id, profile: me().id, action, fine: look.fine, ticks: [...look.ticks], reason: look.reason, test: look.test }); look = null; err = ''; await load(); show(); scrollTo(0, 0) } catch (e) { fail(e) } }

  function takeBack(id) {
    const r = rows.find(x => x.id === id); $('dlg').innerHTML = `<div class="dlg"><h2>Take back these photos?</h2><p>${esc(r.title)}. All copies are deleted from this computer’s catalogue photos and can’t be restored here. Your own files are not touched.</p><button class="main" data-c="gone" data-id="${r.id}">Delete them</button> <button data-a="close">Keep them</button></div>`; $('dlg').showModal()
  }
  function show() { if (form) draw(); else if (look) draw2(); else list() }

  const ACT = {
    add: d => start(d.id), again: d => { const r = rows.find(x => x.id === d.id); start(r.item, r) }, search: () => go('search'), stop: () => { form = null; err = ''; show() }, list: () => { look = null; err = ''; show() }, see: d => { $('sheet').close(); form = null; look = null; go('photos') },
    drop: d => { delete form.shots[d.id]; draw() }, mode: d => { mode = d.id; draw() }, uncover: () => { form.shots[taken()[form.at].face].covers.pop(); draw() },
    prev: () => form.step === 2 && form.at ? (mode = 'corners', move(2, form.at - 1)) : (mode = 'corners', move(form.step - 1, form.step === 3 ? taken().length - 1 : 0)),
    next: async () => { if (form.step === 1) { mode = 'corners'; return move(2) } const s = taken()[form.at], x = form.shots[s.face]; if (x.stale) await recheck(x, s.face); const n = x.notes.find(n => n[0] === 'stop'); if (n) return fail(Error(n[1])); mode = 'corners'; form.at + 1 < taken().length ? move(2, form.at + 1) : move(3) },
    send, check: d => check(d.id), big: d => { look.big = +d.id; draw2() }, judge: d => judge(d.id), back: d => takeBack(d.id),
    gone: async d => { try { await api('/api/contribution/withdraw', { id: d.id, profile: me().id }); $('dlg').close(); await load(); err = ''; show() } catch (e) { $('dlg').close(); fail(e) } }
  }
  document.addEventListener('click', e => { const b = e.target.closest('[data-c]'); if (b) ACT[b.dataset.c](b.dataset) })
  box.addEventListener('change', e => {
    const t = e.target, d = t.dataset
    if (d.face && t.files[0]) add(d.face, t.files[0])
    if (d.box) { form.boxes[d.box] = t.checked; draw(); box.querySelector(`[data-box=${d.box}]`).focus() }
    const keep = sel => { draw2(); box.querySelector(sel)?.focus() }
    if (d.tick) { t.checked ? look.ticks.add(d.tick) : look.ticks.delete(d.tick); keep(`[data-tick=${d.tick}]`) } if (t.id === 'c-fine') { look.fine = t.checked; keep('#c-fine') } if (t.id === 'c-test') look.test = t.checked
  })
  box.addEventListener('input', e => { if (e.target.dataset.t) form[e.target.dataset.t] = e.target.value; if (e.target.id === 'c-why') look.reason = e.target.value })

  return {
    load, show,
    /** What an item's window adds: the approved photos, and the way in. */
    extra(id) {
      const on = rows.filter(r => r.item === id && r.status === 'shown'), wait = rows.filter(r => r.item === id && ['waiting', 'fix', 'unsettled'].includes(r.status)).length
      return `<div class="given">${on.map(r => `<figure><div class="thumbs">${r.photos.map(p => `<img src="${pic(r, p)}" alt="${esc(p.label)}">`).join('')}</div><figcaption>${r.label}. Photo by ${esc(r.credit || 'an anonymous collector')}</figcaption></figure>`).join('')}<button data-c="add" data-id="${esc(id)}">Add a photo to the catalogue</button>${wait ? ` <button class="quiet" data-c="see">${many(wait, 'copy').replace('copys', 'copies')} not shown yet</button>` : ''}</div>`
    },
    unsettled(el) { const x = rows.filter(r => r.status === 'unsettled'); if (x.length) el.insertAdjacentHTML('afterbegin', `<div class="say"><h2>Photos of an uncertain version</h2>${x.map(r => `<p>${esc(r.title)}: ${esc(r.reason)}</p>`).join('')}<button data-c="see">See these photos</button></div>`) }
  }
}
