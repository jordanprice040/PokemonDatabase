// "For your review": things no source settles yet, and what the person can say about each one. Answers are saved in their profile
// and are never read by the catalogue. They reach the people who keep it only when the person copies or saves them and sends them on.
const Review = (() => {
  const SAID = { own: 'I own this', skip: 'Skip' }
  const answered = r => !!(r && (r.answer || r.note?.trim()))
  // The answers as plain text, in the order of the list. The id lets us find the question again if its name has changed.
  function text(list, said, day) {
    const names = new Map(list.map(u => [u.id, u.name])), ids = [...list.map(u => u.id), ...Object.keys(said).filter(i => !names.has(i))].filter(i => answered(said[i]))
    const part = (a, title) => { const mine = ids.filter(i => (said[i].answer || '') === a); return mine.length ? `\n${title}\n${mine.map(i => { const t = said[i].note?.trim(); return `- ${names.get(i) || said[i].name} [${i}]\n${t ? `  Note: ${t.replace(/\r?\n/g, '\n  ')}\n` : ''}` }).join('')}` : '' }
    return `Oddbinder review answers, ${day}\n${list.filter(u => answered(said[u.id])).length} of ${list.length} answered\n${part('own', 'I own this')}${part('', 'Notes')}${part('skip', 'Skip')}`
  }
  function page({ $, esc, lib, list, top = () => { } }) {
    const box = $('unsure'), drafts = new Map, line = (c, m, t) => `<li class="${c}" data-m="${m}">${t}</li>`; let only = '', shown = null, wait
    const key = id => lib.me().id + ' ' + id, saved = id => lib.me().reviews?.[id], note = id => drafts.get(key(id)) ?? saved(id)?.note ?? ''
    // Also written down at once, because a page that is reloaded doesn't wait for a save.
    const NOTED = 'noted ', jot = (k, v) => { try { v == null ? localStorage.removeItem(NOTED + k) : localStorage.setItem(NOTED + k, v) } catch { } }
    try { for (const k of Object.keys(localStorage)) if (k.startsWith(NOTED) && list.some(u => u.id === k.split(' ')[2])) drafts.set(k.slice(NOTED.length), localStorage.getItem(k)) } catch { }
    const all = () => { const r = { ...lib.me().reviews }; for (const u of list) if (drafts.has(key(u.id))) r[u.id] = { answer: '', name: u.name, ...r[u.id], note: note(u.id) }; return r }
    const fits = u => !only || answered(all()[u.id]) === (only === 'done')
    async function put(pid, id, change) {
      const name = list.find(u => u.id === id).name
      try { await lib.review(pid, id, was => ({ answer: was?.answer || '', note: was?.note || '', name, ...change })); return true } catch (e) { if (/no longer exists/.test(e.message)) return true; lib.toast(e.message); return false }        // a note for a profile that was removed has nowhere to go
    }
    // A note is saved shortly after the last key, and at once when the page is put away.
    const flush = () => { clearTimeout(wait); return Promise.all([...drafts].map(async ([k, v]) => { const [pid, id] = k.split(' '); if (await put(pid, id, { note: v }) && drafts.get(k) === v) { drafts.delete(k); jot(k) } counts() })) }
    function counts() {
      const r = all(), k = list.filter(u => answered(r[u.id])).length; if (!$('u-count')) return
      $('u-count').textContent = `${k} of ${list.length} answered`; $('u-send').hidden = !Object.values(r).some(answered); $('u-none').hidden = !$('u-send').hidden; if ($('u-send').hidden) $('u-text').hidden = true
      for (const b of box.querySelectorAll('[data-u=only]')) b.setAttribute('aria-pressed', b.dataset.id === only)
      for (const b of box.querySelectorAll('[data-u=say]')) b.setAttribute('aria-pressed', (r[b.dataset.id]?.answer || '') === b.dataset.v)
    }
    const card = u => `<div class="card asked"><h3>${esc(u.name)}</h3><ul>${line('y', '✓', esc(u.known))}${line('w', '?', esc(u.why))}${line('w', '→', 'Would settle it: ' + esc(u.settle[0].toLowerCase() + u.settle.slice(1)))}</ul>${u.url ? `<p><a href="${esc(u.url)}" target="_blank" rel="noopener">Where it was found</a></p>` : ''}
      <div class="chips" role="group" aria-label="Your answer: ${esc(u.name)}">${Object.entries(SAID).map(([v, t]) => `<button data-u="say" data-id="${esc(u.id)}" data-v="${v}" aria-pressed="false">${t}</button>`).join('')}</div>
      <details${note(u.id) ? ' open' : ''}><summary>Add a note</summary><textarea rows="3" maxlength="1000" data-note="${esc(u.id)}" aria-label="Note: ${esc(u.name)}" placeholder="What you know, or what you can photograph">${esc(note(u.id))}</textarea></details></div>`
    function draw() {
      if (shown === lib.me().id && box.contains(document.activeElement) && document.activeElement.matches('textarea')) return counts()      // don't take the field away from someone typing in it
      shown = lib.me().id; const rows = list.filter(fits)
      box.innerHTML = `<h2>${list.length} things we could not confirm</h2><p class="dim lead">None of these are in the catalogue as facts. Say if you own one, add what you know, or skip it.</p>
        <div class="say"><div role="status"><h3 id="u-count"></h3></div><p>Your answers are saved with your collection. They don’t change the catalogue, and nothing is sent until you send it.</p><p id="u-none" class="dim">Once you answer one, you can copy your answers or save them as a file here.</p>
        <div id="u-send" class="chips" hidden><button class="main" data-u="copy">Copy my answers</button><button data-u="file">Save as a file</button></div><textarea id="u-text" rows="8" readonly hidden aria-label="Your answers as text"></textarea></div>
        <div class="chips" role="group" aria-label="Show">${[['', 'All'], ['todo', 'Not answered'], ['done', 'Answered']].map(([v, t]) => `<button data-u="only" data-id="${v}">${t}</button>`).join('')}</div>` +
        ([...new Set(rows.map(u => u.group))].map(g => `<div class="sec"><h2>${esc(g)}</h2>${rows.filter(u => u.group === g).map(card).join('')}</div>`).join('') || `<div class="empty"><h3>${only === 'done' ? 'No answers yet' : 'You’ve answered all of them'}</h3></div>`)
      top(box); counts()
    }
    const now = () => text(list, all(), new Date().toLocaleDateString('en-CA'))
    const U = {
      only: d => { only = d.id; flush(); draw(); box.querySelector(`[data-u=only][data-id="${only}"]`).focus({ preventScroll: true }) },
      say: async d => { await put(lib.me().id, d.id, { answer: saved(d.id)?.answer === d.v ? '' : d.v }); counts() },
      // The text is made before anything is waited for: a phone only lets a page copy straight after a tap.
      copy: async () => { const t = now(); flush(); try { await navigator.clipboard.writeText(t); lib.toast('Copied. Paste it in the chat.') } catch { const f = $('u-text'); f.value = t; f.hidden = false; f.focus(); f.select(); lib.toast('This browser didn’t allow copying. The text is selected, so you can copy it yourself.') } },
      file: async () => { const t = now(); flush(); try { await lib.save('oddbinder-review-answers.txt', t, 'text/plain') } catch (e) { if (e.name !== 'AbortError') lib.toast(e.message) } }
    }
    box.addEventListener('click', e => { const b = e.target.closest('[data-u]'); if (b) U[b.dataset.u](b.dataset) })
    box.addEventListener('input', e => { const id = e.target.dataset.note; if (!id) return; drafts.set(key(id), e.target.value); jot(key(id), e.target.value); counts(); clearTimeout(wait); wait = setTimeout(flush, 600) })
    box.addEventListener('change', e => { if (e.target.dataset.note) flush() })
    document.addEventListener('visibilitychange', () => { if (document.hidden) flush() }); addEventListener('pagehide', flush)
    lib.also('unsure', draw); if (drafts.size) flush()
  }
  return Object.assign(page, { text })
})()
if (typeof module !== 'undefined') module.exports = Review
