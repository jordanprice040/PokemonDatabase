// The set pages and the "Which version do I have?" guide. Texts and question wording come from data/guides.json.
// Versions holds the rules and no page code, so tests/guide_test.js can run it on its own.
const Versions = (() => {
  // A higher weight means the detail is harder to see or judge, so it is asked about later.
  const HARD = { back: .8, border: .85, lang: .9, number: 1, printing: 1.1, marks: 1.1, size: 1.1, finish: 1.2, set: 1.6 }, FIELDS = Object.keys(HARD), NONE = 'none'
  // null means our list doesn't say. That is never read as a yes or as a no.
  const value = (i, f) => f === 'number' ? i.number || i.more?.number || null : f in HARD && !['lang', 'set'].includes(f) ? i.more?.[f] || null : i[f] || null
  // A number typed as 4 also fits one listed as 004 or 4/102.
  const same = (f, x, v) => x === v || f === 'number' && v !== NONE && x !== NONE && Core.sameNumber(x, v)
  // answers: { f, how: 'is' | 'other' | 'skip', v }. 'other' means none of the listed values. Each item left carries gaps, the answered details our list doesn't have for it.
  function left(items, answers) {
    const use = answers.filter(a => a.how !== 'skip'), out = []
    next: for (const i of items) {
      const gaps = []
      for (const { f, how, v } of use) {
        if (f === 'dex') { if (!i.dex.includes(v)) continue next; continue }
        const x = value(i, f); if (x === null) { gaps.push(f); continue }
        if (how !== 'is' || !same(f, x, v)) continue next
      }
      out.push({ i, gaps })
    }
    return out.sort((a, b) => a.gaps.length - b.gaps.length)
  }
  const values = (rows, f) => { const m = new Map; let unknown = 0; for (const { i } of rows) { const v = value(i, f); v === null ? unknown++ : m.set(v, (m.get(v) || 0) + 1) } return { m, unknown } }
  // How many items an answer to f would leave on average, or Infinity when it can't separate them.
  function cost(rows, f) {
    const { m, unknown } = values(rows, f), n = rows.length; if (!m.size || m.size === 1 && !unknown) return Infinity
    let e = unknown * unknown / n; for (const c of m.values()) e += c / n * (c + unknown); return e < n ? e * HARD[f] : Infinity
  }
  // The detail to ask about next. Product type and line come first, because the other questions depend on them.
  function next(rows, answers) {
    if (rows.length < 2) return null; const done = new Set(answers.map(a => a.f))
    for (const f of ['kind', 'line']) if (!done.has(f) && values(rows, f).m.size > 1) return f
    return FIELDS.filter(f => !done.has(f)).map(f => [f, cost(rows, f)]).filter(x => x[1] < Infinity).sort((a, b) => a[1] - b[1])[0]?.[0] || null
  }
  // What can be said: 'none', 'one' (one version fits and nothing about it is unknown), 'likely' (one fits everything, others can't be ruled out), or 'open'. settle lists the skipped details that would help.
  function verdict(rows, answers) {
    const sure = rows.filter(r => !r.gaps.length), settle = answers.filter(a => a.how === 'skip' && (['kind', 'line'].includes(a.f) ? values(rows, a.f).m.size > 1 : a.f !== 'dex' && cost(rows, a.f) < Infinity)).map(a => a.f)
    return { state: !rows.length ? 'none' : sure.length === 1 && rows.length === 1 ? 'one' : sure.length === 1 && answers.some(a => a.how !== 'skip' && !['kind', 'line', 'dex'].includes(a.f)) ? 'likely' : 'open', sure: sure.map(r => r.i), rest: rows.filter(r => r.gaps.length), settle }
  }
  return { NONE, same, value, values, left, next, verdict }
})()

const Guide = ({ $, esc, lib, go, texts }) => {
  const n = x => x.toLocaleString('en-US'), many = (c, w) => `${n(c)} ${w}${c === 1 ? '' : 's'}`, slug = s => Core.norm(s).replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''), low = s => s[0].toLowerCase() + s.slice(1)
  const about = l => ({ history: [], tips: [], unknown: [], ask: {}, ...texts.lines[l] })
  const by = t => (t.by || []).map(k => texts.sources[k]).map(([name, url]) => url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(name)}</a>` : esc(name)).join(', ')
  const cite = t => t.by ? `<small class="by">${t.disputed ? 'Disputed. ' : ''}Source: ${by(t)}</small>` : ''

  // ---- every line, counted once for each catalogue ---------------------------------------------------
  let made = {}
  function lines() {
    const items = lib.items(); if (made.of === items) return made.map
    const map = new Map
    for (const i of items) {
      if (!i.line) continue; let l = map.get(i.line); if (!l) map.set(i.line, l = { name: i.line, id: slug(i.line), n: 0, kinds: new Map, sets: new Map, from: null, to: null, undated: 0 })
      l.n++; l.kinds.set(i.kind, (l.kinds.get(i.kind) || 0) + 1); l.sets.set(i.set, i.s); if (i.year) { l.from = Math.min(l.from ?? i.year, i.year); l.to = Math.max(l.to ?? i.year, i.year) } else l.undated++
    }
    for (const l of map.values()) l.kind = [...l.kinds].sort((a, b) => b[1] - a[1])[0][0]
    made = { of: items, map }; return map
  }
  const years = l => !l.from ? 'Years not known' : l.from === l.to ? String(l.from) : `${l.from} to ${l.to}`
  const bar = r => `<i style="--w:${100 * r.have / r.all}%"${r.have ? '' : ' class="nil"'}></i>`

  // ---- set pages ---------------------------------------------------------------------------------------
  let line = null, all = false
  function sets() {
    const l = line && [...lines().values()].find(x => x.id === line); l ? one(l) : index()
  }
  function index() {
    const got = Core.progress(lib.items(), lib.has, 'line'), kinds = new Map; for (const l of lines().values()) kinds.set(l.kind, [...(kinds.get(l.kind) || []), l])
    $('sets').innerHTML = `<h2>Product lines</h2><p class="dim lead">Pick a line to see where it came from, how much of it you have, and how to tell its lookalikes apart.</p>${line ? '<p role="status">That line isn’t in the catalogue. Choose one below.</p>' : ''}` + [...kinds].map(([k, ls]) => `<div class="sec"><h3>${esc(k)}</h3><div class="lines">${ls.sort((a, b) => a.name.localeCompare(b.name, 'en')).map(l => {
      const r = got.get(l.name), t = about(l.name).tips.length
      return `<button class="linecard k-${slug(k)}" data-g="line" data-id="${esc(l.id)}"><b>${esc(l.name)}</b><span>${many(l.n, 'item')} · ${years(l)}</span>${t ? `<span>${many(t, 'lookalike tip')}</span>` : ''}<span class="have">${bar(r)}${r.have ? `You have ${n(r.have)}` : 'None yet'}</span></button>`
    }).join('')}</div></div>`).join('')
  }
  function one(l) {
    const a = about(l.name), mine = lib.items().filter(i => i.line === l.name), r = Core.progress(mine, lib.has, 'line').get(l.name), bySet = [...Core.progress(mine, lib.has, 'set')].sort((x, y) => !!y[1].have - !!x[1].have || x[0].localeCompare(y[0], 'en', { numeric: true })), show = all ? bySet : bySet.slice(0, 12)
    const wanted = mine.filter(i => lib.has(i) === 'wanted').length
    $('sets').innerHTML = `<button class="quiet" data-g="lines">All product lines</button><h2 id="linename" tabindex="-1">${esc(l.name)}</h2><p class="dim">${many(l.n, 'item')} in ${many(l.sets.size, 'set')} · ${years(l)}${l.from && l.undated ? `, and ${n(l.undated)} with no known year` : ''}. You have ${n(r.have)}.</p>
    <div class="chips"><button class="main" data-g="start" data-id="${esc(l.id)}">Which version do I have?</button><button data-g="browse" data-line="${esc(l.name)}">Browse the items</button></div>
    <div class="linepage"><div>
    <div class="sec"><h3>History</h3>${a.history.map(t => `<div class="fact"><p>${t.on ? `<b>${esc(t.on)}.</b> ` : ''}${esc(t.text)}</p>${cite(t)}</div>`).join('') || '<p class="dim">We haven’t found a source for this line’s history yet, so nothing is written here.</p>'}</div>
    <div class="sec"><h3>Telling lookalikes apart</h3>${a.tips.map(t => `<div class="fact"><h4>${esc(t.title)}</h4><p>${t.on ? `${esc(t.on)}: ` : ''}${esc(t.text)}</p>${cite(t)}</div>`).join('') || '<p class="dim">No sourced tips yet. The version guide can still narrow an item down from what the catalogue lists.</p>'}</div>
    ${a.unknown.length ? `<div class="sec"><h3>Still unknown</h3><ul>${a.unknown.map(t => `<li class="w" data-m="?">${esc(t)}</li>`).join('')}</ul></div>` : ''}</div>
    <div class="sec"><h3>Your progress</h3><p><b>${n(r.have)} of ${n(r.all)}</b>${wanted ? `, and ${n(wanted)} on your wishlist` : ''}</p><div class="total">${bar(r)}</div>
    ${show.map(([s, x]) => `<div class="prog"><span>${esc(s.startsWith(l.name + ', ') ? s.slice(l.name.length + 2) : s)}<br><small>${n(x.have)} of ${n(x.all)}</small></span>${bar(x)}<button data-g="browse" data-set="${esc(s)}"${x.have && x.have < x.all ? ' data-missing="1"' : ''} aria-label="${x.have && x.have < x.all ? 'Show missing from' : 'Show'} ${esc(s)}">${x.have && x.have < x.all ? 'Show missing' : 'Show'}</button></div>`).join('')}${bySet.length > show.length ? `<p style="margin-top:12px"><button data-g="allsets">Show all ${n(bySet.length)} sets</button></p>` : ''}</div></div>`
  }

  // ---- the version guide -----------------------------------------------------------------------------------
  const NAME = { dex: 'Pokémon', kind: 'Type', line: 'Line', lang: 'Language', number: 'Number', back: 'Back', border: 'Border', finish: 'Surface', printing: 'Printing', marks: 'Mark', size: 'Size', set: 'Set' }
  let answers = [], begun = false, typed = '', more = 12
  const base = { kind: { q: 'What kind of thing is it?' }, line: { q: 'Which product line is it from?', help: 'If you don’t know, skip this. The questions after it still work, but there will be more left at the end.' } }
  const lineNow = rows => { const m = Versions.values(rows, 'line').m; return m.size === 1 ? [...m.keys()][0] : null }
  const ask = (f, l) => ({ ...base[f], ...texts.ask[f], ...(l && about(l).ask[f]) })
  const word = (f, v, l) => { if (f === 'dex') return lib.names()[v - 1]; if (f === 'number' && v === Versions.NONE) return 'No number on it'; const s = ask(f, l).labels?.[v] || v; return s[0].toUpperCase() + s.slice(1) }
  const said = (a, l) => a.how === 'skip' ? 'can’t tell' : a.how === 'other' ? 'none of those listed' : word(a.f, a.v, l)
  function start(first = []) { answers = first; begun = !!first.length; typed = ''; more = 12; go('guide'); draw(); scrollTo(0, 0) }
  function draw() {
    if (!begun) {
      $('guide').innerHTML = `<h2>Which version do I have?</h2><p class="lead">Answer a few questions about the item in your hand, and the list of versions gets shorter. If you can’t tell, say so. If the catalogue can’t tell either, you’ll see that too.</p>
      <form id="g-poke" class="gform"><label>Which Pokémon is on it?<input name="p" autocorrect="off" autocapitalize="none" spellcheck="false" list="dexlist" autocomplete="off" placeholder="Name or Pokédex number" value="${esc(typed)}"></label><p class="err" role="alert"></p><button class="main">Start</button> <button type="button" data-g="nopoke">There’s no Pokémon, or I don’t know</button></form>`; return
    }
    const rows = Versions.left(lib.items(), answers), l = lineNow(rows), f = Versions.next(rows, answers), v = Versions.verdict(rows, answers)
    $('guide').innerHTML = `<h2>Which version do I have?</h2><div class="chips said">${answers.map((a, k) => `<button data-g="drop" data-id="${k}" aria-label="${NAME[a.f]}: ${esc(said(a, l))}. Change this answer">${NAME[a.f]}: <b>${esc(said(a, l))}</b> ✕</button>`).join('')}<button class="quiet" data-g="over">Start over</button></div><div class="guide"><div aria-live="polite">${f ? question(f, rows, l) : answer(rows, v, l)}</div><div>${rows.length ? shortlist(rows, v, f) : ''}</div></div>`
  }
  function question(f, rows, l) {
    const t = ask(f, l), { m } = Versions.values(rows, f), opts = [...m].sort((a, b) => ['kind', 'line'].includes(f) ? b[1] - a[1] : (a[0] === Versions.NONE) - (b[0] === Versions.NONE) || a[0].localeCompare(b[0], 'en', { numeric: true })), none = !['kind', 'line'].includes(f)
    const pick = opts.length <= 8 ? `<div class="opts">${opts.map(([v]) => `<button data-g="is" data-f="${f}" data-v="${esc(v)}">${esc(word(f, v, l))}</button>`).join('')}</div>` : f === 'number' ? `<form id="g-num" class="gform"><label>Number<input name="v" autocomplete="off" placeholder="e.g. ${esc(opts[0][0])}"></label><p class="err" role="alert"></p><button class="main">Next</button>${m.has(Versions.NONE) ? ` <button type="button" data-g="is" data-f="number" data-v="${Versions.NONE}">No number on it</button>` : ''}</form>` : `<form id="g-pick" data-f="${f}" class="gform"><label>${NAME[f]}<select name="v"><option value="">Choose one</option>${opts.map(([v]) => `<option value="${esc(v)}">${esc(word(f, v, l))}</option>`).join('')}</select></label><button class="main">Next</button></form>`
    return `<div class="ask"><h3 id="g-q" tabindex="-1">${esc(t.q)}</h3>${t.help ? `<p>${esc(t.help)}</p>` : ''}${t.by ? cite(t) : ''}${pick}<div class="opts alt">${none ? `<button data-g="other" data-f="${f}">None of these</button>` : ''}<button data-g="skip" data-f="${f}">I can’t tell</button></div></div>`
  }
  function answer(rows, v, l) {
    const real = answers.some(a => a.how !== 'skip' && !['dex', 'kind', 'line'].includes(a.f)), caution = '<p class="dim">This rests on your answers and on what our catalogue lists. It can’t spot a fake, or a version nobody has listed.</p>', un = l && about(l).unknown.length ? `<details><summary>What is still unknown about ${esc(l)}</summary><ul>${about(l).unknown.map(t => `<li class="w" data-m="?">${esc(t)}</li>`).join('')}</ul></details>` : ''
    const settle = v.settle.length ? `<p><b>What would settle it:</b> ${v.settle.map(f => low(NAME[f])).join(', ')}. You said you couldn’t tell, so look again or ask the seller for a clearer photo.</p>` : ''
    const say = {
      none: ['Nothing in our catalogue fits all of that', '<p>One of the answers may be off, or this version isn’t listed yet. Remove an answer above to widen the search, or add it as your own item.</p><button data-a="addown">Add your own item</button>'],
      one: [real ? 'One version fits' : 'Our catalogue lists only one', `<p><b>${esc(v.sure[0]?.title)}</b></p>${caution}`],
      likely: ['One version fits best, but it isn’t certain', `<p><b>${esc(v.sure[0]?.title)}</b> fits everything you said. ${v.rest.length === 1 ? 'One other can’t' : `${n(v.rest.length)} others can’t`} be ruled out, because our catalogue doesn’t record every detail you gave.</p>${settle}${caution}`],
      open: ['We can’t tell which one it is', `<p>${rows.length === 1 ? 'One version is left, but our catalogue doesn’t record every detail you gave, so it isn’t certain.' : `${n(rows.length)} versions still fit, and no other detail in our catalogue separates them. Compare the names in the list with your item.`}</p>${settle}${caution}`]
    }[v.state]
    return `<div class="say"><h3 id="g-q" tabindex="-1">${say[0]}</h3>${say[1]}${un}${l && v.state !== 'one' && about(l).tips.length ? `<p style="margin:12px 0 0"><button data-g="line" data-id="${slug(l)}">Lookalike tips for ${esc(l)}</button></p>` : ''}</div>`
  }
  const hit = ({ i, gaps }) => `<div class="hit">${lib.tile(i, { mini: 1 })}<div><h3><button data-a="item" data-id="${esc(i.id)}">${esc(i.title)}</button></h3><p>${lib.meta(i)}</p>${gaps.length ? `<p>Not recorded: ${gaps.map(f => low(NAME[f])).join(', ')}</p>` : ''}</div>${lib.acts(i.id)}</div>`
  function shortlist(rows, v, f) {
    if (f && rows.length > 60) return `<p><b>${many(rows.length, 'version')}</b> still ${rows.length === 1 ? 'fits' : 'fit'}.</p>`
    const sure = rows.filter(r => !r.gaps.length), rest = rows.filter(r => r.gaps.length), part = (h, x, k) => x.length ? `<h3>${h}</h3>${x.slice(0, k).map(hit).join('')}` : '', a = sure.slice(0, more).length
    return part(rest.length ? `Fits everything you said (${n(sure.length)})` : `Still fits (${n(sure.length)})`, sure, more) + part(`Can’t be ruled out (${n(rest.length)})`, rest, more - a) + (rows.length > more ? `<p style="margin-top:12px"><button data-g="more">Show more</button></p>` : '')
  }

  // When the page is drawn again by something else, such as the official cards arriving, what was typed, its message and the place on the page stay.
  function redraw() {
    const form = () => $('guide').querySelector('#g-poke, #g-num'), f = form(), was = f && { id: f.id, v: f.querySelector('input').value, err: f.querySelector('.err').textContent }, at = document.activeElement?.id
    draw(); const t = form(); if (was && t?.id === was.id) { t.querySelector('input').value = was.v; t.querySelector('.err').textContent = was.err } if (at === 'g-q') focus('g-q')
  }

  // ---- events ------------------------------------------------------------------------------------------------
  const focus = id => $(id)?.focus({ preventScroll: true })
  const add = a => { answers = [...answers.filter(x => x.f !== a.f), a]; more = 12; draw(); focus('g-q'); const y = $('guide').getBoundingClientRect().top; if (y < 0) scrollBy(0, y) }
  const nameOf = id => [...lines().values()].find(l => l.id === id)?.name
  const G = {
    line: d => { all = false; $('sheet').close(); go('sets/' + d.id); scrollTo(0, 0); focus('linename') }, lines: () => { go('sets'); scrollTo(0, 0) }, allsets: () => { all = true; sets() },
    browse: d => { go('search'); lib.filter(d.set ? { set: d.set, sort: 'number', ...(d.missing ? { mine: 'missing' } : {}) } : { line: d.line, sort: 'dex' }); scrollTo(0, 0) },
    // The questions ask for the Pokémon first, and keep the line when they start from a line's page.
    start: d => { answers = [{ f: 'line', how: 'is', v: nameOf(d.id) }]; begun = false; typed = ''; go('guide'); draw(); scrollTo(0, 0) },
    check: d => { const i = lib.items().find(x => x.id === d.id); $('sheet').close(); start([...(i.dex[0] ? [{ f: 'dex', how: 'is', v: i.dex[0] }] : []), { f: 'line', how: 'is', v: i.line }]) },
    nopoke: () => { begun = true; answers = [{ f: 'dex', how: 'skip' }, ...answers]; draw(); focus('g-q') }, over: () => { start() }, more: () => { more += 24; draw() },
    drop: d => { answers = answers.filter((_, k) => k !== +d.id); if (!answers.length) begun = false; draw(); focus('g-q') },
    is: d => add({ f: d.f, how: 'is', v: d.v }), other: d => add({ f: d.f, how: 'other' }), skip: d => add({ f: d.f, how: 'skip' })
  }
  document.addEventListener('click', e => { const b = e.target.closest('[data-g]'); if (b) G[b.dataset.g](b.dataset) })
  // In WebKit, Enter only closes the open list of names, so a name that is already complete is sent from here.
  $('guide').addEventListener('keydown', e => { const f = e.target.form; if (e.key === 'Enter' && !e.isComposing && e.target.tagName === 'INPUT' && f?.id === 'g-poke' && lib.pokemon(e.target.value.trim())) { e.preventDefault(); f.requestSubmit() } })
  $('guide').addEventListener('submit', e => {
    e.preventDefault(); const t = e.target
    if (t.id === 'g-pick') { const v = t.elements.v.value; if (v) add({ f: t.dataset.f, how: 'is', v }) }
    if (t.id === 'g-num') { const v = t.elements.v.value.trim(), known = [...Versions.values(Versions.left(lib.items(), answers), 'number').m.keys()]; if (v && known.some(x => Versions.same('number', x, v))) add({ f: 'number', how: 'is', v }); else t.querySelector('.err').textContent = v ? 'No version in our list has that number. Check it once more. If it’s right, choose “None of these”.' : 'Type the number, or choose one of the buttons.' }
    if (t.id === 'g-poke') { typed = t.elements.p.value.trim(); const d = lib.pokemon(typed); if (!d) { t.querySelector('.err').textContent = typed ? `No Pokémon called “${typed}”. Pick one from the list, or use its Pokédex number.` : 'Type a name or a Pokédex number.'; return } begun = true; answers = [{ f: 'dex', how: 'is', v: d }, ...answers.filter(a => a.f !== 'dex')]; draw(); focus('g-q') }
  })
  lib.also('sets', sets); lib.also('guide', redraw)
  // Called before a page is shown, with what follows the page name in the address: #sets/topsun.
  return { at(page, rest) { if (page === 'sets') { if (line !== (rest || null)) all = false; line = rest || null } } }
}
if (typeof module !== 'undefined') module.exports = Versions
