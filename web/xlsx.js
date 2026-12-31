// Reads the first sheet of an .xlsx file as rows of text, in the browser. The same rules as finder/sheets.py, which the PC app uses.
const Xlsx = (() => {
  const MAX_PART = 60e6, MAX_ROWS = 5000, MAX_COLS = 60, big = () => { throw Object.assign(Error('That spreadsheet is too large.'), { plain: true }) }
  async function unzip(buf) {
    const v = new DataView(buf); let e = buf.byteLength - 22; while (e >= 0 && v.getUint32(e, true) !== 0x06054b50) e--
    const files = new Map; let p = v.getUint32(e + 16, true)
    for (let n = v.getUint16(e + 10, true); n--;) { const a = v.getUint16(p + 28, true); files.set(new TextDecoder().decode(new Uint8Array(buf, p + 46, a)), [v.getUint16(p + 10, true), v.getUint32(p + 20, true), v.getUint32(p + 42, true)]); p += 46 + a + v.getUint16(p + 30, true) + v.getUint16(p + 32, true) }
    return async name => {
      if (!files.has(name)) return null; const [how, size, at] = files.get(name), start = at + 30 + v.getUint16(at + 26, true) + v.getUint16(at + 28, true); let s = new Blob([new Uint8Array(buf, start, size)]).stream(); if (how === 8) s = s.pipeThrough(new DecompressionStream('deflate-raw')); else if (how) throw Error()
      const out = [], r = s.getReader(); let n = 0; for (let x; !(x = await r.read()).done;) { n += x.value.length; if (n > MAX_PART) big(); out.push(x.value) }
      const d = new DOMParser().parseFromString(await new Blob(out).text(), 'application/xml'); if (d.querySelector('parsererror')) throw Error(); return d
    }
  }
  const kids = (e, n) => [...e.children].filter(x => x.localName === n), words = e => [...e.children].flatMap(x => x.localName === 't' ? [x] : x.localName === 'r' ? kids(x, 't') : []).map(t => t.textContent).join('')      // skips the reading aids kept beside kanji
  async function read(buf) {
    try {
      const part = await unzip(buf), sheet = (await part('xl/workbook.xml')).getElementsByTagNameNS('*', 'sheet')[0], rid = [...sheet.attributes].find(a => a.localName === 'id').value, to = [...(await part('xl/_rels/workbook.xml.rels')).getElementsByTagNameNS('*', 'Relationship')].find(r => r.getAttribute('Id') === rid).getAttribute('Target')
      // http, because Chrome on Windows takes a one-letter scheme for a drive
      const path = new URL(to, 'http://x/xl/').pathname.slice(1), st = await part('xl/sharedStrings.xml'), shared = st ? kids(st.documentElement, 'si').map(words) : [], rows = []
      for (const r of (await part(path)).getElementsByTagNameNS('*', 'row')) {
        const out = []
        for (const c of kids(r, 'c')) {
          let at = 0; for (const ch of (c.getAttribute('r') || '').match(/^[A-Z]+/)?.[0] || '') at = at * 26 + ch.charCodeAt(0) - 64; at = at ? at - 1 : out.length; if (at >= MAX_COLS) continue
          const v = kids(c, 'v')[0], t = c.getAttribute('t'), s = t === 'inlineStr' ? words(kids(c, 'is')[0]) : !v || t === 'e' ? '' : t === 's' ? shared[+v.textContent] : v.textContent; if (s === undefined) throw Error()
          while (out.length <= at) out.push(''); out[at] = s.trim()
        }
        if (out.some(Boolean)) rows.push(out); if (rows.length > MAX_ROWS) throw Object.assign(Error('Import up to 5,000 rows at a time.'), { plain: true })
      }
      return { sheet: sheet.getAttribute('name'), rows }
    } catch (e) { throw e.plain ? e : Error('That file could not be read. Save it as .xlsx or CSV and try again.') }
  }
  return { read }
})()
